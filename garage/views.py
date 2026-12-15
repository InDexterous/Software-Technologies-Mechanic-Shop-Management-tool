from django.shortcuts import render, redirect, get_object_or_404, render, redirect
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q,Prefetch
from decimal import Decimal
from .models import (WorkOrders,WorkOrderTasks,Parts,WorkOrderParts,LaborEntries,Vehicles,ServiceTemplates,
ServiceTemplateTasks,ServiceTemplateParts,AppUsers)
from .forms import (WorkOrderForm,CustomerForm,VehicleForm,WorkOrderTaskForm,WorkOrderDiagnosisForm,
WorkOrderPartForm,LaborEntryForm,MechanicForm,WorkOrderCompletionForm,WorkOrderCancellationForm,
ReceptionistForm,ServiceTemplateForm,ServiceTemplateTaskForm,ServiceTemplatePartForm,AppUserEditForm)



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

            if labor_entry.mechanic:
                labor_entry.mechanic_name_snapshot = (
                    labor_entry.mechanic.full_name
                )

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

            if task.mechanic:
                task.mechanic_name_snapshot = task.mechanic.full_name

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

        work_orders = (
            work_orders.filter(
                vehicle__registration_no__icontains=registration_no
            )
            | work_orders.filter(
                vehicle__registration_no__icontains=latin_version
            )
            | work_orders.filter(
                vehicle__registration_no__icontains=greek_version
            )
        ).distinct()

    # Τα παρακάτω φίλτρα λειτουργούν ανεξάρτητα από την πινακίδα.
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
        work_orders = work_orders.filter(
            status=status
        )

    work_orders = work_orders.select_related(
        "vehicle",
        "vehicle__customer"
    ).order_by("-work_order_id")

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

            existing_part = WorkOrderParts.objects.filter(
                work_order=work_order,
                part=work_order_part.part,
                work_order_task=work_order_part.work_order_task
            ).first()

            if existing_part:
                existing_part.quantity += work_order_part.quantity
                existing_part.save(update_fields=["quantity"])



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

    is_mechanic = request.user.role == "MECHANIC"

    # Εφαρμογή προτύπου Service
    if request.method == "POST" and request.POST.get("action") == "apply_template":

        if request.user.role not in ["OWNER", "RECEPTIONIST", "MECHANIC"]:
            return HttpResponseForbidden(
                "Δεν έχεις δικαίωμα εφαρμογής προτύπων."
            )

        if work_order.status != "PENDING":
            return HttpResponseForbidden(
                "Το δελτίο εργασίας δεν είναι πλέον εκκρεμές."
            )

        # Ο μηχανικός πρέπει να έχει ήδη ανάθεση στο δελτίο.
        if is_mechanic:
            has_assignment = WorkOrderTasks.objects.filter(
                work_order=work_order,
                mechanic=request.user
            ).exists()

            if not has_assignment:
                return HttpResponseForbidden(
                    "Δεν έχεις πρόσβαση σε αυτό το δελτίο εργασίας."
                )

        template_id = request.POST.get("template_id", "").strip()

        if not template_id.isdigit():
            messages.error(request, "Επίλεξε έγκυρο πρότυπο.")
            return redirect(
                "view_work_order",
                work_order_id=work_order_id
            )

        template = get_object_or_404(
            ServiceTemplates,
            template_id=int(template_id),
            is_active=True
        )

        template_tasks = ServiceTemplateTasks.objects.filter(
            template=template
        ).order_by("template_task_id")

        added_tasks = 0
        added_parts = 0

        for template_task in template_tasks:
            now = timezone.now()

            task = WorkOrderTasks.objects.create(
                work_order=work_order,
                task_description=template_task.task_description,
                status="PENDING",
                mechanic=request.user if is_mechanic else None,
                hours_worked=Decimal("0.00"),
                mechanic_name_snapshot=(
                    request.user.full_name if is_mechanic else None
                ),
                created_at=now,
                updated_at=now
            )

            added_tasks += 1

            template_parts = ServiceTemplateParts.objects.filter(
                template_task=template_task
            ).select_related("part")

            for template_part in template_parts:
                WorkOrderParts.objects.create(
                    work_order_task=task,
                    work_order=work_order,
                    part=template_part.part,
                    quantity=template_part.quantity,
                    unit_price_snapshot=template_part.part.unit_price
                )

                added_parts += 1

        messages.success(
            request,
            f"Το πρότυπο εφαρμόστηκε. "
            f"Προστέθηκαν {added_tasks} εργασίες "
            f"και {added_parts} ανταλλακτικά."
        )

        return redirect(
            "view_work_order",
            work_order_id=work_order_id
        )

    # Ολοκλήρωση μεμονωμένης εργασίας από μηχανικό
    if request.method == "POST":

        if not is_mechanic:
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

    # Πρότυπα που μπορούν να εφαρμοστούν
    available_templates = ServiceTemplates.objects.filter(
        is_active=True
    ).order_by("name")

    # Προβολή από μηχανικό
    if is_mechanic:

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
                "available_templates": available_templates,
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
            "available_templates": available_templates,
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

def vehicle_history(request, vehicle_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    vehicle = get_object_or_404(
        Vehicles.objects.select_related("customer"),
        vehicle_id=vehicle_id
    )

    work_orders = (
        WorkOrders.objects
        .filter(vehicle_id=vehicle_id)
        .order_by("-entry_date")
        .prefetch_related(
            Prefetch(
                "workordertasks_set",
                queryset=WorkOrderTasks.objects.select_related("mechanic"),
                to_attr="history_tasks"
            ),
            Prefetch(
                "workorderparts_set",
                queryset=WorkOrderParts.objects.select_related("part"),
                to_attr="history_parts"
            ),
            Prefetch(
                "laborentries_set",
                queryset=LaborEntries.objects.select_related("mechanic"),
                to_attr="history_labor_entries"
            )
        )
    )

    return render(
        request,
        "garage/vehicle_history.html",
        {
            "vehicle": vehicle,
            "work_orders": work_orders
        }
    )

def service_template_list(request):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role not in ["OWNER", "RECEPTIONIST"]:
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα προβολής προτύπων."
        )

    templates = ServiceTemplates.objects.all().order_by("name")

    return render(
        request,
        "garage/service_template_list.html",
        {"templates": templates}
    )

def create_service_template(request):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Μόνο ο ιδιοκτήτης μπορεί να δημιουργήσει πρότυπα."
        )

    if request.method == "POST":
        form = ServiceTemplateForm(request.POST)

        if form.is_valid():
            template = form.save(commit=False)
            template.created_by = request.user
            template.created_at = timezone.now()
            template.save()

            messages.success(
                request,
                "Το πρότυπο δημιουργήθηκε επιτυχώς."
            )

            return redirect("service_template_list")
    else:
        form = ServiceTemplateForm(initial={"is_active": True})

    return render(
        request,
        "garage/service_template_form.html",
        {"form": form}
    )

def service_template_detail(request, template_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Μόνο ο ιδιοκτήτης μπορεί να επεξεργάζεται πρότυπα."
        )

    template = get_object_or_404(
        ServiceTemplates,
        template_id=template_id
    )

    if request.method == "POST":
        form = ServiceTemplateTaskForm(request.POST)

        if form.is_valid():
            task = form.save(commit=False)
            task.template = template
            task.save()

            messages.success(
                request,
                "Η εργασία προστέθηκε στο πρότυπο."
            )

            return redirect(
                "service_template_detail",
                template_id=template_id
            )
    else:
        form = ServiceTemplateTaskForm()

    tasks = (
        ServiceTemplateTasks.objects
        .filter(template=template)
        .order_by("template_task_id")
        .prefetch_related("servicetemplateparts_set__part")
    )

    available_parts = Parts.objects.filter(
        is_active=True
    ).order_by("description")

    return render(
        request,
        "garage/service_template_detail.html",
        {
            "template": template,
            "tasks": tasks,
            "form": form,
            "available_parts": available_parts,
        }
    )

def add_service_template_part(request, template_task_id):
    if not request.user.is_authenticated:
        return redirect("user_login")

    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Μόνο ο ιδιοκτήτης μπορεί να επεξεργάζεται πρότυπα."
        )

    template_task = get_object_or_404(
        ServiceTemplateTasks.objects.select_related("template"),
        template_task_id=template_task_id
    )

    if request.method == "POST":
        form = ServiceTemplatePartForm(request.POST)

        if form.is_valid():
            template_part = form.save(commit=False)
            template_part.template_task = template_task
            template_part.save()

            messages.success(
                request,
                "Το ανταλλακτικό προστέθηκε επιτυχώς."
            )

    return redirect(
        "service_template_detail",
        template_id=template_task.template.template_id
    )


@login_required
def user_list(request):
    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα διαχείρισης χρηστών."
        )

    users = AppUsers.objects.all().order_by("role", "full_name")

    return render(
        request,
        "garage/user_list.html",
        {"users": users}
    )



@login_required
def edit_user(request, user_id):
    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα διαχείρισης χρηστών."
        )

    user = get_object_or_404(AppUsers, user_id=user_id)

    if request.method == "POST":
        form = AppUserEditForm(request.POST, instance=user)

        if form.is_valid():
            new_role = form.cleaned_data["role"]
            new_is_active = form.cleaned_data["is_active"]

            # Προστασία του συνδεδεμένου OWNER
            if user.user_id == request.user.user_id:
                if new_role != "OWNER" or not new_is_active:
                    messages.error(
                        request,
                        "Δεν μπορείς να αλλάξεις τον ρόλο ή να "
                        "απενεργοποιήσεις τον δικό σου λογαριασμό."
                    )
                    return redirect("edit_user", user_id=user.user_id)

            # Προστασία του τελευταίου ενεργού OWNER
            if user.role == "OWNER" and user.is_active:
                will_remain_owner = (
                    new_role == "OWNER" and new_is_active
                )

                if not will_remain_owner:
                    other_active_owners = AppUsers.objects.filter(
                        role="OWNER",
                        is_active=True
                    ).exclude(user_id=user.user_id).count()

                    if other_active_owners == 0:
                        messages.error(
                            request,
                            "Πρέπει να υπάρχει τουλάχιστον ένας "
                            "ενεργός OWNER."
                        )
                        return redirect("edit_user", user_id=user.user_id)

            form.save()

            messages.success(
                request,
                "Ο χρήστης ενημερώθηκε επιτυχώς."
            )
            return redirect("user_list")

    else:
        form = AppUserEditForm(instance=user)

    return render(request, "garage/user_edit.html", {
        "form": form,
        "edited_user": user,
    })




@login_required
def delete_user(request, user_id):
    if request.user.role != "OWNER":
        return HttpResponseForbidden(
            "Δεν έχεις δικαίωμα διαχείρισης χρηστών."
        )

    if request.method != "POST":
        return HttpResponseForbidden(
            "Η διαγραφή επιτρέπεται μόνο με POST."
        )

    user = get_object_or_404(AppUsers, user_id=user_id)

    if user.user_id == request.user.user_id:
        messages.error(
            request,
            "Δεν μπορείς να διαγράψεις τον λογαριασμό σου."
        )
        return redirect("user_list")

    if user.role == "OWNER":
        messages.error(
            request,
            "Δεν επιτρέπεται η διαγραφή λογαριασμού OWNER."
        )
        return redirect("user_list")

    # Οι παλιές εργασίες και εργατοώρες διατηρούνται
    # μέσω των mechanic_name_snapshot.
    historical_relations = {
        "WorkOrderTasks",
        "LaborEntries",
    }

    for relation in AppUsers._meta.related_objects:
        related_model = relation.related_model

        if related_model.__name__ in historical_relations:
            continue

        field_name = relation.field.name

        if related_model._base_manager.filter(
            **{field_name: user}
        ).exists():
            messages.error(
                request,
                "Ο χρήστης έχει άλλες συνδεδεμένες εγγραφές. "
                "Δεν επιτρέπεται η διαγραφή του."
            )
            return redirect("user_list")

    username = user.username
    user.delete()

    messages.success(
        request,
        f"Ο χρήστης {username} διαγράφηκε επιτυχώς. "
        "Το ιστορικό εργασιών και εργατοωρών διατηρήθηκε."
    )

    return redirect("user_list")
