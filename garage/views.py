from django.shortcuts import render, redirect, get_object_or_404, render, redirect
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Q
from decimal import Decimal
from .models import (WorkOrders, WorkOrderTasks,Parts, WorkOrderParts,LaborEntries)
from .forms import (WorkOrderForm,CustomerForm,VehicleForm,WorkOrderTaskForm,WorkOrderDiagnosisForm,
WorkOrderPartForm,LaborEntryForm,MechanicForm,WorkOrderCompletionForm,WorkOrderCancellationForm,ReceptionistForm)



def work_order_financial_summary(request, work_order_id):
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα πρόσβασης στην οικονομική σύνοψη."
        )
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    labor_entries = LaborEntries.objects.filter(
        work_order=work_order
    ).select_related(
        'mechanic',
        'work_order_task'
    )

    parts = WorkOrderParts.objects.filter(
        work_order=work_order
    ).select_related(
        'part',
        'work_order_task'
    )

    labor_rows = [
        {
            'entry': entry,
            'line_total': (
                entry.hours *
                (entry.hourly_rate or Decimal('0.00'))
            ).quantize(Decimal('0.01'))
        }
        for entry in labor_entries
    ]

    part_rows = [
        {
            'item': item,
            'line_total': (
                item.quantity * item.unit_price_snapshot
            ).quantize(Decimal('0.01'))
        }
        for item in parts
    ]

    labor_total = sum(
        (row['line_total'] for row in labor_rows),
        Decimal('0.00')
    )

    parts_total = sum(
        (row['line_total'] for row in part_rows),
        Decimal('0.00')
    )

    subtotal = labor_total + parts_total

    vat_rate = work_order.vat_rate_snapshot or Decimal('0.0000')
    vat_percentage = vat_rate * 100
    vat_amount = subtotal * vat_rate

    # Στρογγυλοποίηση στα δύο δεκαδικά
    labor_total = labor_total.quantize(Decimal('0.01'))
    parts_total = parts_total.quantize(Decimal('0.01'))
    subtotal = subtotal.quantize(Decimal('0.01'))
    vat_amount = vat_amount.quantize(Decimal('0.01'))
    grand_total = (subtotal + vat_amount).quantize(Decimal('0.01'))

    return render(
        request,
        'garage/work_order_financial_summary.html',
        {
            'work_order': work_order,
            'labor_entries': labor_entries,
            'parts': parts,
            'labor_rows': labor_rows,
            'part_rows': part_rows,
            'labor_total': labor_total,
            'parts_total': parts_total,
            'subtotal': subtotal,
            'vat_rate': vat_rate,
            'vat_amount': vat_amount,
            'grand_total': grand_total,
            'vat_percentage': vat_percentage,
        }
    )



def create_mechanic(request):
    if not request.user.is_authenticated or request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα δημιουργίας μηχανικών."
        )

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

def create_receptionist(request):
    if not request.user.is_authenticated or request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα δημιουργίας γραμματείας."
        )

    if request.method == "POST":
        form = ReceptionistForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("create_receptionist")
    else:
        form = ReceptionistForm()

    return render(
        request,
        "garage/receptionist_form.html",
        {"form": form}
    )


def add_labor_entry(request, work_order_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role not in ["OWNER", "RECEPTIONIST", "MECHANIC"]:
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα καταχώρισης εργατοωρών."
        )

    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    if work_order.status != "PENDING":
        return redirect("work_order_list")

    is_mechanic = request.user.role == "MECHANIC"

    if is_mechanic:
        has_assignment = WorkOrderTasks.objects.filter(
            work_order=work_order,
            mechanic=request.user
        ).exists()

        if not has_assignment:
            return HttpResponseForbidden(
                "Δεν έχεις δικαίωμα καταχώρισης σε αυτό το δελτίο."
            )

    if request.method == "POST":
        form = LaborEntryForm(
            request.POST,
            work_order=work_order,
            user=request.user
        )

        if form.is_valid():
            labor_entry = form.save(commit=False)
            labor_entry.work_order = work_order
            labor_entry.created_at = timezone.now()

            if is_mechanic:
                labor_entry.mechanic = request.user
                labor_entry.hourly_rate = work_order.hourly_rate_snapshot

            labor_entry.save()

            return redirect(
                "add_labor_entry",
                work_order_id=work_order_id
            )
    else:
        form = LaborEntryForm(
            work_order=work_order,
            user=request.user
        )

    labor_entries = LaborEntries.objects.filter(
        work_order=work_order
    ).select_related(
        "mechanic",
        "work_order_task"
    )

    if is_mechanic:
        labor_entries = labor_entries.filter(
            mechanic=request.user
        )

    return render(
        request,
        "garage/labor_entry_form.html",
        {
            "form": form,
            "work_order": work_order,
            "labor_entries": labor_entries,
            "is_mechanic": is_mechanic,
        }
    )


def add_work_order_task(request, work_order_id):
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα προσθήκης εργασιών."
        )

    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    if work_order.status != "PENDING":
        return redirect(
            "edit_work_order_diagnosis",
            work_order_id=work_order_id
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
                work_order_id=work_order_id
            )
    else:
        form = WorkOrderTaskForm()

    tasks = WorkOrderTasks.objects.filter(
        work_order=work_order
    )

    return render(
        request,
        "garage/work_order_task_form.html",
        {
            "form": form,
            "work_order": work_order,
            "tasks": tasks,
        }
    )

def create_customer(request):
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα δημιουργίας πελατών."
        )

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
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα δημιουργίας οχημάτων."
        )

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
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα δημιουργίας δελτίων εργασίας."
        )

    if request.method == "POST":
        form = WorkOrderForm(request.POST)

        if form.is_valid():
            work_order = form.save(commit=False)
            now = timezone.now()
            work_order.status = "PENDING"
            work_order.entry_date = now
            work_order.created_at = now
            work_order.updated_at = now
            work_order.opened_by = request.user
            work_order.save()
            return redirect("create_work_order")
    else:
        form = WorkOrderForm()

    return render(request, "garage/work_order_form.html", {"form": form})


def edit_work_order_diagnosis(request, work_order_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id,
    )

    can_edit = work_order.status == "PENDING"

    if request.method == "POST" and can_edit:
        form = WorkOrderDiagnosisForm(
            request.POST,
            instance=work_order
        )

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

    if not can_edit:
        for field in form.fields.values():
            field.disabled = True

    tasks = WorkOrderTasks.objects.filter(
        work_order=work_order
    )

    return render(
        request,
        "garage/work_order_diagnosis_form.html",
        {
            "form": form,
            "work_order": work_order,
            "tasks": tasks,
            "can_edit": can_edit,
        },
    )


def work_order_list(request):
    if not request.user.is_authenticated:
        return redirect("user_login")

    # Βασικό queryset
    if request.user.role == "MECHANIC":
        assigned_work_order_ids = WorkOrderTasks.objects.filter(
            mechanic=request.user
        ).values_list(
            "work_order_id",
            flat=True
        ).distinct()

        work_orders = WorkOrders.objects.filter(
            work_order_id__in=assigned_work_order_ids
        )
    else:
        work_orders = WorkOrders.objects.all()

    work_orders = work_orders.select_related(
        "vehicle",
        "vehicle__customer"
    ).order_by("-work_order_id")

    # Κριτήρια αναζήτησης
    order_id = request.GET.get("work_order_id", "").strip()
    registration_no = request.GET.get("registration_no", "").strip()
    make = request.GET.get("make", "").strip()
    model = request.GET.get("model", "").strip()
    customer_name = request.GET.get("customer_name", "").strip()
    status = request.GET.get("status", "").strip()

    if order_id:
        if order_id.isdigit():
            work_orders = work_orders.filter(
                work_order_id=int(order_id)
            )
        else:
            work_orders = work_orders.none()

    if registration_no:
        greek_to_latin = str.maketrans({
            "Α": "A", "Β": "B", "Ε": "E",
            "Ζ": "Z", "Η": "H", "Ι": "I",
            "Κ": "K", "Μ": "M", "Ν": "N",
            "Ο": "O", "Ρ": "P", "Τ": "T",
            "Υ": "Y", "Χ": "X",
            "α": "a", "β": "b", "ε": "e",
            "ζ": "z", "η": "h", "ι": "i",
            "κ": "k", "μ": "m", "ν": "n",
            "ο": "o", "ρ": "p", "τ": "t",
            "υ": "y", "χ": "x",
        })

        latin_to_greek = str.maketrans(
            "ABEZHIKMNOPTYXabez hikmnoptyx".replace(" ", ""),
            "ΑΒΕΖΗΙΚΜΝΟΡΤΥΧαβεζηικμνορτυχ"
        )

        latin_version = registration_no.translate(greek_to_latin)
        greek_version = registration_no.translate(latin_to_greek)

        work_orders = work_orders.filter(
            vehicle__registration_no__icontains=registration_no
        ) | work_orders.filter(
            vehicle__registration_no__icontains=latin_version
        ) | work_orders.filter(
            vehicle__registration_no__icontains=greek_version
        )

        work_orders = work_orders.distinct()

        if make:
            work_orders = work_orders.filter(
                vehicle__make__icontains=make
            )

        if model:
            work_orders = work_orders.filter(
                vehicle__model__icontains=model
            )

        if customer_name:
            work_orders = work_orders.filter(
                vehicle__customer__full_name__icontains=customer_name
            )

        if status in ["PENDING", "COMPLETED", "CANCELLED"]:
            work_orders = work_orders.filter(status=status)

    return render(
        request,
        "garage/work_order_list.html",
        {
            "work_orders": work_orders,
            "filters": {
                "work_order_id": order_id,
                "registration_no": registration_no,
                "make": make,
                "model": model,
                "customer_name": customer_name,
                "status": status,
            },
        },
    )


def add_work_order_part(request, work_order_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role not in ["OWNER", "RECEPTIONIST", "MECHANIC"]:
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα προσθήκης ανταλλακτικών."
        )

    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    if work_order.status != "PENDING":
        return redirect("work_order_list")

    is_mechanic = request.user.role == "MECHANIC"

    if is_mechanic:
        has_assignment = WorkOrderTasks.objects.filter(
            work_order=work_order,
            mechanic=request.user
        ).exists()

        if not has_assignment:
            return HttpResponseForbidden(
                "Δεν έχεις πρόσβαση σε αυτό το δελτίο."
            )

    if request.method == "POST":
        form = WorkOrderPartForm(
            request.POST,
            work_order=work_order,
            user=request.user
        )

        if form.is_valid():
            work_order_part = form.save(commit=False)
            work_order_part.work_order = work_order
            work_order_part.unit_price_snapshot = (
                work_order_part.part.unit_price
            )
            work_order_part.save()

            return redirect(
                "add_work_order_part",
                work_order_id=work_order_id
            )
    else:
        form = WorkOrderPartForm(
            work_order=work_order,
            user=request.user
        )

    parts = WorkOrderParts.objects.filter(
        work_order=work_order
    ).select_related(
        "part",
        "work_order_task"
    )

    return render(
        request,
        "garage/work_order_part_form.html",
        {
            "form": form,
            "work_order": work_order,
            "parts": parts,
            "is_mechanic": is_mechanic,
        }
    )


def complete_work_order(request, work_order_id):
    if (
        not request.user.is_authenticated
        or request.user.role not in ["OWNER", "RECEPTIONIST"]
    ):
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα ολοκλήρωσης δελτίων εργασίας."
        )

    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    if work_order.status != "PENDING":
        return redirect("work_order_list")

    if request.method == "POST":
        form = WorkOrderCompletionForm(
            request.POST,
            instance=work_order
        )

        if form.is_valid():
            work_order = form.save(commit=False)
            work_order.status = "COMPLETED"
            work_order.updated_at = timezone.now()
            work_order.save()

            WorkOrderTasks.objects.filter(
                work_order=work_order,
                status="PENDING"
            ).update(
                status="COMPLETED",
                updated_at=timezone.now()
            )

            return redirect("work_order_list")
    else:
        form = WorkOrderCompletionForm(
            instance=work_order,
            initial={
                "exit_date": timezone.localtime()
            }
        )

    return render(
        request,
        "garage/complete_work_order.html",
        {
            "form": form,
            "work_order": work_order,
        }
    )



def cancel_work_order(request, work_order_id):
    work_order = get_object_or_404(
        WorkOrders,
        work_order_id=work_order_id
    )

    # Μόνο ο ιδιοκτήτης επιτρέπεται να ακυρώνει δελτία.
    if not request.user.is_authenticated or request.user.role != "OWNER":
        print("AUTHENTICATED:", request.user.is_authenticated)
        print("USER:", request.user)
        print("USER ID:", request.user.pk)
        print("ROLE:", getattr(request.user, "role", None))
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα ακύρωσης δελτίων εργασίας."
        )

    # Ακύρωση επιτρέπεται μόνο σε εκκρεμή δελτία.
    if work_order.status != "PENDING":
        return redirect("work_order_list")

    if request.method == "POST":
        form = WorkOrderCancellationForm(request.POST)

        if form.is_valid():
            work_order.cancellation_reason = (
                form.cleaned_data["cancellation_reason"]
            )
            work_order.cancelled_by = request.user
            work_order.status = "CANCELLED"
            work_order.updated_at = timezone.now()

            work_order.save()

            return redirect("work_order_list")

    else:
        form = WorkOrderCancellationForm()

    return render(
        request,
        "garage/cancel_work_order.html",
        {
            "work_order": work_order,
            "form": form,
        }
    )



def view_work_order(request, work_order_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    work_order = get_object_or_404(
        WorkOrders.objects.select_related(
            "vehicle",
            "vehicle__customer"
        ),
        work_order_id=work_order_id
    )

    # Ολοκλήρωση μεμονωμένης εργασίας από μηχανικό
    if request.method == "POST":

        if request.user.role != "MECHANIC":
            return HttpResponseForbidden(
                "Δεν έχεις δικαίωμα ολοκλήρωσης εργασιών."
            )

        if work_order.status != "PENDING":
            return HttpResponseForbidden(
                "Το δελτίο εργασίας δεν είναι πλέον εκκρεμές."
            )

        task_id = request.POST.get("task_id")

        task = get_object_or_404(
            WorkOrderTasks,
            work_order_task_id=task_id,
            work_order=work_order,
            mechanic=request.user
        )

        if task.status != "PENDING":
            return HttpResponseForbidden(
                "Η εργασία δεν είναι πλέον εκκρεμής."
            )

        task.status = "COMPLETED"
        task.updated_at = timezone.now()
        task.save(update_fields=["status", "updated_at"])

        return redirect(
            "view_work_order",
            work_order_id=work_order_id
        )

    # Προβολή από μηχανικό
    if request.user.role == "MECHANIC":

        has_assignment = WorkOrderTasks.objects.filter(
            work_order=work_order,
            mechanic=request.user
        ).exists()

        if not has_assignment:
            return HttpResponseForbidden(
                "Δεν έχεις πρόσβαση σε αυτό το δελτίο εργασίας."
            )

        tasks = WorkOrderTasks.objects.filter(
            work_order=work_order,
            mechanic=request.user
        ).select_related("mechanic")

        return render(
            request,
            "garage/work_order_detail.html",
            {
                "work_order": work_order,
                "tasks": tasks,
                "parts": [],
                "labor_entries": [],
                "is_mechanic": True,
            }
        )

    # Προβολή από OWNER / RECEPTIONIST
    tasks = WorkOrderTasks.objects.filter(
        work_order=work_order
    ).select_related("mechanic")

    parts = WorkOrderParts.objects.filter(
        work_order=work_order
    ).select_related("part", "work_order_task")

    labor_entries = LaborEntries.objects.filter(
        work_order=work_order
    ).select_related("mechanic", "work_order_task")

    return render(
        request,
        "garage/work_order_detail.html",
        {
            "work_order": work_order,
            "tasks": tasks,
            "parts": parts,
            "labor_entries": labor_entries,
            "is_mechanic": False,
        }
    )

def home(request):
    if not request.user.is_authenticated:
        return redirect("user_login")

    return render(request, "garage/home.html")

def user_login(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and user.is_active:
            login(request, user)
            return redirect("home")

        messages.error(request, "Λανθασμένο όνομα χρήστη ή κωδικός.")

    return render(request, "garage/login.html")


def user_logout(request):
    logout(request)
    return redirect("user_login")