from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from core.locking import lock_listing, release_if_expired
from core.models import Listing, Reservation

from .forms import ListingForm


PUBLIC_LIST_STATUSES = (Listing.Status.AVAILABLE, Listing.Status.RESERVED)
PUBLIC_DETAIL_STATUSES = (*PUBLIC_LIST_STATUSES, Listing.Status.COMPLETED)


def listings(request):
    public = Listing.objects.filter(status__in=PUBLIC_LIST_STATUSES)
    keyword = request.GET.get("q", "").strip()[:60]
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "").strip()[:40]
    if category not in Listing.Category.values:
        category = ""

    results = public.select_related("seller")
    if keyword:
        results = results.filter(title__icontains=keyword)
    if category:
        results = results.filter(category=category)
    if campus:
        results = results.filter(campus__iexact=campus)

    return render(request, "items/list.html", {
        "page_obj": Paginator(results, 20).get_page(request.GET.get("page")),
        "keyword": keyword,
        "category": category,
        "campus": campus,
        "categories": Listing.Category.choices,
        "campuses": public.order_by("campus").values_list("campus", flat=True).distinct(),
    })


def detail(request, pk):
    listing = get_object_or_404(
        Listing.objects.select_related("seller"),
        pk=pk,
        status__in=PUBLIC_DETAIL_STATUSES,
    )
    return render(request, "items/detail.html", {"listing": listing})


@login_required
@require_http_methods(["GET", "POST"])
def create(request):
    form = ListingForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        listing = form.save(commit=False)
        listing.seller = request.user
        listing.status = Listing.Status.AVAILABLE
        listing.save()
        messages.success(request, "物品已发布，可以在公开列表找到它。")
        return redirect("items:detail", pk=listing.pk)
    return render(request, "items/form.html", {"form": form, "heading": "发布闲置"})


def _owned_listings(user):
    expired_hold = Reservation.objects.filter(
        listing_id=OuterRef("pk"),
        status=Reservation.Status.ACTIVE,
        expires_at__lte=timezone.now(),
    )
    return Listing.objects.filter(seller=user).annotate(has_expired_hold=Exists(expired_hold))


@login_required
def mine(request):
    return render(request, "items/mine.html", {"listings": _owned_listings(request.user)})


def _locked_owned(request, pk):
    # Check ownership before taking a lock, then recheck before releasing an expired hold.
    if not Listing.objects.filter(pk=pk, seller=request.user).exists():
        raise Http404
    try:
        state = lock_listing(pk)
    except Listing.DoesNotExist as exc:
        raise Http404 from exc
    if state.listing.seller_id != request.user.pk:
        raise Http404
    release_if_expired(state)
    return state


def _conflict(request, message):
    return render(request, "items/conflict.html", {"message": message}, status=409)


@login_required
@require_http_methods(["GET", "POST"])
def edit(request, pk):
    if request.method == "GET":
        listing = get_object_or_404(_owned_listings(request.user), pk=pk)
        can_edit = listing.status == Listing.Status.AVAILABLE or (
            listing.status == Listing.Status.RESERVED and listing.has_expired_hold
        )
        if not can_edit:
            return _conflict(request, "当前状态的物品不能编辑。")
        form = ListingForm(instance=listing)
    else:
        with transaction.atomic():
            state = _locked_owned(request, pk)
            listing = state.listing
            if listing.status != Listing.Status.AVAILABLE or state.active is not None:
                return _conflict(request, "物品当前不能编辑，请刷新后查看状态。")
            form = ListingForm(request.POST, instance=listing)
            if form.is_valid():
                form.save()
                messages.success(request, "物品信息已更新。")
                return redirect("items:detail", pk=pk)
    return render(request, "items/form.html", {"form": form, "heading": "编辑闲置"})


def _change_status(request, pk, expected, target, message):
    with transaction.atomic():
        state = _locked_owned(request, pk)
        listing = state.listing
        if listing.status != expected or state.active is not None:
            return _conflict(request, "物品状态已变化，当前无法执行此操作。")
        listing.status = target
        listing.save(update_fields=("status", "updated_at"))
    messages.success(request, message)
    return redirect("items:mine")


@require_POST
@login_required
def take_off(request, pk):
    return _change_status(
        request, pk, Listing.Status.AVAILABLE, Listing.Status.OFF_SHELF, "物品已下架。",
    )


@require_POST
@login_required
def relist(request, pk):
    return _change_status(
        request, pk, Listing.Status.OFF_SHELF, Listing.Status.AVAILABLE, "物品已重新上架。",
    )
