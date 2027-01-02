from django.core.exceptions import ValidationError
from django.forms import ModelForm
from .models import Room,User
from django.contrib.auth.forms import UserCreationForm


class MyUserCreationForm(UserCreationForm):
    class Meta:
        model=User
        fields=['name','username','email','password1','password2']

#create form creating a new room by user

class RoomForm(ModelForm):
    class Meta:
        model=Room
        fields = ['name', 'description', 'capacity']

    def clean_capacity(self):
        capacity = self.cleaned_data['capacity']
        if self.instance.pk and capacity < self.instance.participants.count():
            raise ValidationError('Capacity cannot be below the current participant count.')
        return capacity
        
        
class UserForm(ModelForm):
    class Meta:
        model=User
        fields= ['avatar','name','username','email','bio']
