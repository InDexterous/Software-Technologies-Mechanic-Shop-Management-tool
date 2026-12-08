from django.shortcuts import render, redirect
from django.utils import timezone

from .forms import WorkOrderForm, CustomerForm, VehicleForm


def create_customer(request):
    if request.method == "POST":
        form = CustomerForm(request.POST)

        if form.is_valid():
            customer = form.save(commit=False)
            now = timezone.now()
            customer.created_at = now
            customer.updated_at = now
            customer.save()
            return redirect("create_customer")
    else:
        form = CustomerForm()

    return render(request, "garage/customer_form.html", {"form": form})


def create_vehicle(request):
    if request.method == "POST":
        form = VehicleForm(request.POST)

        if form.is_valid():
            vehicle = form.save(commit=False)
            now = timezone.now()
            vehicle.created_at = now
            vehicle.updated_at = now
            vehicle.save()
            return redirect("create_vehicle")
    else:
        form = VehicleForm()

    return render(request, "garage/vehicle_form.html", {"form": form})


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