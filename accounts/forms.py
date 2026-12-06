from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth import get_user_model

User = get_user_model()
USERNAME_FIELD = User.USERNAME_FIELD  # e.g. 'email' or 'username'


def _existing_fields(names):
    """Keep only field names that actually exist on the User model."""
    model_fields = {f.name for f in User._meta.get_fields()}
    return [n for n in names if n in model_fields]


class LoginForm(AuthenticationForm):
    """Login form — AuthenticationForm already uses USERNAME_FIELD internally."""
    pass


class RegisterForm(UserCreationForm):
    """Registration form built from the model's real fields."""

    class Meta:
        model = User
        # start from the login field + password fields, then add any extras that exist
        fields = tuple(
            [USERNAME_FIELD]
            + _existing_fields(['email', 'first_name', 'last_name', 'role', 'phone'])
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            css = 'form-control'
            if isinstance(field.widget, forms.CheckboxInput):
                css = 'form-check-input'
            field.widget.attrs.setdefault('class', css)


class ProfileForm(forms.ModelForm):
    """Self-service profile edit — only fields that exist on the model."""

    class Meta:
        model = User
        fields = tuple(
            _existing_fields(
                ['first_name', 'last_name', 'email', 'phone', 'avatar', 'bio']
            )
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class UserForm(forms.ModelForm):
    """Admin/staff edit of any user."""

    class Meta:
        model = User
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')