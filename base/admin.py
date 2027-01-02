from django import forms
from django.contrib import admin
from .models import Room,Topic,Message,User
# Register your models here.

class AdminRoomForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        if 'capacity' in data and 'participants' in data:
            if data['participants'].count() > data['capacity']:
                self.add_error('capacity', 'Capacity cannot be below the selected participant count.')
        return data


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    form = AdminRoomForm

    def get_queryset(self, request):
        rooms = super().get_queryset(request)
        # Django wraps admin change-form POSTs in a transaction.
        return rooms.select_for_update() if request.method == 'POST' else rooms


admin.site.register(Message)
admin.site.register(Topic)
admin.site.register(User)

