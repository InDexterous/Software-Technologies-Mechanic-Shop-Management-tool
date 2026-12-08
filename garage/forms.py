from django import forms
from .models import WorkOrders, Customers, Vehicles


class WorkOrderForm(forms.ModelForm):
    class Meta:
        model = WorkOrders
        fields = [
            "vehicle",
            "odometer_km",
            "odometer_reason",
            "customer_complaint",
            "diagnosis",
        ]
        widgets = {
            "odometer_reason": forms.TextInput(attrs={"placeholder": "Αιτία καταγραφής χιλιομέτρων, αν χρειάζεται"}),
            "customer_complaint": forms.Textarea(attrs={"rows": 3}),
            "diagnosis": forms.Textarea(attrs={"rows": 3}),
        }

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customers
        fields = [
            "full_name",
            "tax_number",
            "phone",
            "email",
            "address",
        ]


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicles
        fields = [
            "customer",
            "registration_no",
            "vin",
            "make",
            "model",
            "first_registration_date",
            "fuel",
            "engine_cc",
            "engine_number",
        ]