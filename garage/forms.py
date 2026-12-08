from django import forms
from .models import WorkOrders, Customers, Vehicles
from django.utils import timezone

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
            raise forms.ValidationError("υπάρχει ήδη πελάτης με αυτό το email.")

        return email
    def clean_tax_number(self):
        tax_number = self.cleaned_data["tax_number"].strip()

        if not tax_number.isdigit():
            raise forms.ValidationError("Το ΑΦΜ πρέπει να περιέχει μόνο αριθμούς.")

        if len(tax_number) != 9:
            raise forms.ValidationError("Το ΑΦM πρέπει να αποτελείται από 9 ψηφία.")

        if Customers.objects.filter(tax_number=tax_number).exists():
            raise forms.ValidationError("Υπάρχει ήδη πελάτης με αυτόν τον ΑΦM.")

        return tax_number
    
    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        digits = "".join(char for char in phone if char.isdigit())
        if len(digits) < 10:
            raise forms.ValidationError("Το κινητό πρέπει να έχει τουλάχιστον 10 ψηφία.")

        return phone

class VehicleForm(forms.ModelForm):
    customer = forms.ModelChoiceField(
        queryset=Customers.objects.all(),
        label="Πελάτης",
        empty_label="Επιλέξτε πελάτη",
    )

    fuel = forms.ChoiceField(
        label="Καύσιμο",
        choices=[
            ("", "Επιλέξτε καύσιμο"),
            ("Βενζίνη", "Βενζίνη"),
            ("Diesel", "Πετρέλαιο (Diesel)"),
            ("LPG", "Υγραέριο (LPG)"),
            ("CNG", "Φυσικό αέριο (CNG)"),
            ("Ηλεκτρικό", "Ηλεκτρικό"),
            ("Υβριδικό", "Υβριδικό (βενζίνη/ηλεκτρικό)"),
            ("Plug-in υβριδικό", "Plug-in υβριδικό"),
            ("Υδρογόνο", "Υδρογόνο"),
            ("Άλλο", "Άλλο"),
        ],
    )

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
        labels = {
            "customer": "Πελάτης",
            "registration_no": "Αριθμός κυκλοφορίας",
            "vin": "Αριθμός πλαισίου (VIN)",
            "make": "Κατασκευαστής",
            "model": "Μοντέλο",
            "first_registration_date": "Ημερομηνία πρώτης κυκλοφορίας",
            "fuel": "Καύσιμο",
            "engine_cc": "Κυβισμός (κ.εκ.)",
            "engine_number": "Αριθμός κινητήρα",
        }

    def clean_registration_no(self):
        registration_no = self.cleaned_data["registration_no"].strip().upper()

        query = Vehicles.objects.filter(registration_no__iexact=registration_no)
        if self.instance.pk:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise forms.ValidationError(
                "Αυτός ο αριθμός κυκλοφορίας έχει ήδη καταχωριστεί."
            )

        return registration_no

    def clean_vin(self):
        vin = self.cleaned_data["vin"].strip().upper()

        if len(vin) != 17:
            raise forms.ValidationError(
                "Το VIN πρέπει να αποτελείται από 17 χαρακτήρες."
            )

        query = Vehicles.objects.filter(vin__iexact=vin)
        if self.instance.pk:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise forms.ValidationError(
                "Αυτός ο αριθμός πλαισίου έχει ήδη καταχωριστεί."
            )

        return vin

    def clean_first_registration_date(self):
        registration_date = self.cleaned_data["first_registration_date"]

        if registration_date and registration_date > timezone.localdate():
            raise forms.ValidationError(
                "Η ημερομηνία πρώτης κυκλοφορίας δεν μπορεί να είναι μελλοντική."
            )

        return registration_date

    def clean_engine_cc(self):
        engine_cc = self.cleaned_data["engine_cc"]

        if engine_cc is not None and engine_cc < 0:
            raise forms.ValidationError("Ο κυβισμός δεν μπορεί να είναι αρνητικός.")

        return engine_cc