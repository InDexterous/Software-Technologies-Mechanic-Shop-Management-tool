from django.shortcuts import render, redirect
from django.utils import timezone

from .forms import WorkOrderForm


def create_work_order(request):
    if request.method == "POST":
        form = WorkOrderForm(request.POST)

        if form.is_valid():
            work_order = form.save(commit=False)

            now = timezone.now()
            work_order.status = "PENDING"
            work_order.entry_date = now
            work_order.created_at = now
            work_order.updated_at = now

            work_order.save()
            return redirect("create_work_order")
    else:
        form = WorkOrderForm()

    return render(request, "garage/work_order_form.html", {"form": form})