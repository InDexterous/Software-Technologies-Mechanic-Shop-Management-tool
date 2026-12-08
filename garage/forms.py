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
    tax_number = forms.CharField(
        label="ΑΦΜ",
        required=True,
        max_length=9,
        min_length=9,
    )
    email = forms.EmailField(
        label="Email",
        required=True,
    )

    class Meta:
        model = Customers
        fields = [
            "full_name",
            "tax_number",
            "phone",
            "email",
            "address",
        ]
        labels = {
            "full_name": "Ονοματεπώνυμο",
            "phone": "Τηλέφωνο",
            "address": "Διεύθυνση",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if Customers.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Αυτό το email έχει ήδη καταχωριθεί.")

        return email
    def clean_tax_number(self):
        tax_number = self.cleaned_data["tax_number"].strip()

        if Customers.objects.filter(tax_number=tax_number).exists():
            raise forms.ValidationError("Αυτό το ΑΦΜ έχει ήδη καταχωριθεί.")

        return tax_number
    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        digits = "".join(char for char in phone if char.isdigit())
        if len(digits) < 10:
            raise forms.ValidationError("Το κινητό πρέπει να έχει τουλάχιστον 10 ψηφία.")

        return phone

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