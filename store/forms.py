from django import forms
from django.contrib.auth import authenticate
from .models import CustomUser, UserProfile


class RegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, label="Пароль")

    class Meta:
        model = CustomUser
        fields = ['email', 'gamer_tag', 'password']

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email")
    password = forms.CharField(widget=forms.PasswordInput, label="Пароль")

    def clean(self):
        cleaned = super().clean()
        user = authenticate(email=cleaned.get('email'), password=cleaned.get('password'))
        if not user:
            raise forms.ValidationError("Неверный email или пароль.")
        cleaned['user'] = user
        return cleaned


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['favorite_platform', 'bio']