from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from decimal import Decimal
from .models import WorkOrders, WorkOrderTasks,Parts, WorkOrderParts,LaborEntries
from .forms import (WorkOrderForm,CustomerForm,VehicleForm,WorkOrderTaskForm,WorkOrderDiagnosisForm,WorkOrderPartForm,LaborEntryForm,MechanicForm)

def work_order_financial_summary(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    labor_entries = LaborEntries.objects.filter(
        work_order=work_order
    )

    parts = WorkOrderParts.objects.filter(
        work_order=work_order
    )

    labor_total = sum(
        (entry.hours * entry.hourly_rate
         for entry in labor_entries),
        Decimal('0.00')
    )

    parts_total = sum(
        (part.quantity * part.unit_price_snapshot
         for part in parts),
        Decimal('0.00')
    )

    subtotal = labor_total + parts_total

    vat_rate = work_order.vat_rate_snapshot or Decimal('0.0000')
    vat_amount = subtotal * vat_rate

    grand_total = subtotal + vat_amount

    return render(
        request,
        'garage/work_order_financial_summary.html',
        {
            'work_order': work_order,
            'labor_total': labor_total,
            'parts_total': parts_total,
            'subtotal': subtotal,
            'vat_rate': vat_rate,
            'vat_amount': vat_amount,
            'grand_total': grand_total,
        }
    )

def create_mechanic(request):
    if request.method == "POST":
        form = MechanicForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("create_mechanic")
    else:
        form = MechanicForm()

    return render(
        request,
        "garage/mechanic_form.html",
        {"form": form}
    )


def add_labor_entry(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    if request.method == 'POST':
        form = LaborEntryForm(
            request.POST,
            work_order=work_order
        )

        if form.is_valid():
            labor_entry = form.save(commit=False)
            labor_entry.work_order = work_order
            labor_entry.created_at = timezone.now()
            labor_entry.save()

            return redirect(
                'add_labor_entry',
                work_order_id=work_order_id
            )
    else:
        form = LaborEntryForm(work_order=work_order)

    labor_entries = LaborEntries.objects.filter(
        work_order=work_order
    ).select_related('mechanic', 'work_order_task')

    return render(
        request,
        'garage/labor_entry_form.html',
        {
            'form': form,
            'work_order': work_order,
            'labor_entries': labor_entries,
        }
    )


def add_work_order_task(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id,
    )

    if request.method == "POST":
        form = WorkOrderTaskForm(request.POST)

        if form.is_valid():
            task = form.save(commit=False)
            task.work_order = work_order
            task.status = "PENDING"
            task.created_at = timezone.now()
            task.updated_at = timezone.now()
            task.save()

            return redirect(
                "add_work_order_task",
                work_order_id=work_order_id,
            )
    else:
        form = WorkOrderTaskForm()

    tasks = WorkOrderTasks.objects.filter(work_order=work_order)

    return render(
        request,
        "garage/work_order_task_form.html",
        {
            "form": form,
            "work_order": work_order,
            "tasks": tasks,
        },
    )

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
def edit_work_order_diagnosis(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id,
    )

    if request.method == "POST":
        form = WorkOrderDiagnosisForm(request.POST, instance=work_order)

        if form.is_valid():
            work_order = form.save(commit=False)
            work_order.updated_at = timezone.now()
            work_order.save()
            return redirect(
                "edit_work_order_diagnosis",
                work_order_id=work_order.work_order_id,
            )
    else:
        form = WorkOrderDiagnosisForm(instance=work_order)

    tasks = WorkOrderTasks.objects.filter(work_order=work_order)

    return render(
        request,
        "garage/work_order_diagnosis_form.html",
        {
            "form": form,
            "work_order": work_order,
            "tasks": tasks,
        },
    )

def work_order_list(request):
    work_orders = WorkOrders.objects.select_related("vehicle").order_by("-work_order_id")

    return render(
        request,
        "garage/work_order_list.html",
        {"work_orders": work_orders},
    )

def add_work_order_part(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id,
    )

    if request.method == "POST":
        form = WorkOrderPartForm(request.POST, work_order=work_order)

        if form.is_valid():
            work_order_part = form.save(commit=False)
            work_order_part.work_order = work_order
            work_order_part.unit_price_snapshot = work_order_part.part.unit_price
            work_order_part.save()

            return redirect(
                "add_work_order_part",
                work_order_id=work_order_id,
            )
    else:
        form = WorkOrderPartForm(work_order=work_order)

    parts = WorkOrderParts.objects.filter(
        work_order=work_order
    ).select_related("part", "work_order_task")

    return render(
        request,
        "garage/work_order_part_form.html",
        {
            "form": form,
            "work_order": work_order,
            "parts": parts,
        },
    )