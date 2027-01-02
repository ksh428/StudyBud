from email import message
from multiprocessing import context
from pickle import NONE
from pickletools import read_uint1
from pydoc import pager
from pydoc_data.topics import topics
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from .models import Room,Topic,Message,User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate,login,logout
from django.views.decorators.http import require_POST
from .forms import RoomForm,UserForm,MyUserCreationForm


from django.db import transaction
from django.db.models import Q

def loginPage(request):
    page='login'
    if request.user.is_authenticated:
        return redirect('home')

    if request.method=='POST':
        email=request.POST.get('email').lower()
        password=request.POST.get('password')
        try:
            user=User.objects.get(email=email)
        except:
            messages.error(request, 'User does not exists')
        
        user =authenticate(request,email=email,password=password)
        if user is not None:
            messages.success(request, 'Profile details updated.')
            login(request,user)
            return redirect('home')
        else :
            messages.error(request, 'Username or password is invalid')

    context={'page':page}
    return render(request,'base/login_register.html',context)

@require_POST
def logoutuser(request):
    logout(request)
    return redirect('home')

def registeruser(request):
    page='register'
    form=MyUserCreationForm()
    if request.method=='POST':
        form=MyUserCreationForm(request.POST)
        if form.is_valid():
            user=form.save(commit=False)
            user.username=user.username.lower()
            user.save()
            login(request,user)
            return redirect('home')
        else :
            messages.error(request,'an error occured')



    context={'page':page,'form':form}
    return render(request,'base/login_register.html',context)


def home(request):
    q = request.GET.get('q', '')
    room_messages = Message.objects.filter(room__topic__name__icontains=q)
    context = {'room_messages': room_messages}
    return render(request,'base/home.html',context)


def room(request,pk):
    room=Room.objects.get(id=pk)
    #get the meaasges of this particular room
    room_messages=room.message_set.all()
    participants=room.participants.all()
    is_participant = request.user.is_authenticated and participants.filter(pk=request.user.pk).exists()
    if request.method=='POST':
        if not request.user.is_authenticated:
            return redirect('login')
        if not is_participant:
            messages.info(request, 'Join this room before sending messages.')
            return redirect('room', pk=room.id)
        message=Message.objects.create(
            user=request.user,
            room=room,
            body=request.POST['body']
        )
        return redirect('room',pk=room.id)

    context={
        'room':room,
        'room_messages':room_messages,
        'participants':participants,
        'is_participant':is_participant,
    }
    return render(request,'base/room.html',context)

@login_required(login_url='login')
@require_POST
@transaction.atomic
def roomMembership(request, pk):
    # All joins, leaves and capacity edits serialize on this room row.
    room = get_object_or_404(Room.objects.select_for_update(), pk=pk)
    action = request.POST.get('action')

    if action == 'join':
        if room.participants.filter(pk=request.user.pk).exists():
            return redirect('room', pk=pk)
        if room.participants.count() >= room.capacity:
            messages.error(request, 'This room is full.')
        else:
            room.participants.add(request.user)
    elif action == 'leave':
        room.participants.remove(request.user)
    else:
        return HttpResponse('Invalid membership action', status=400)

    return redirect('room', pk=room.pk)


def userProfile(request,pk):
    user=User.objects.get(id=pk)
    room_messages=user.message_set.all()
    context={'user':user,'room_messages':room_messages}
    return render(request,'base/profile.html',context)

@login_required(login_url='login')
def createRoom(request):
    return room_form(request)


@login_required(login_url='login')
def updateRoom(request, pk):
    rooms = Room.objects.select_for_update() if request.method == 'POST' else Room.objects.all()
    with transaction.atomic():
        room = get_object_or_404(rooms, pk=pk)
        if request.user != room.host:
            return HttpResponse('Not allowed here', status=403)
        return room_form(request, room)


def room_form(request, room=None):
    form = RoomForm(instance=room)
    topic_name = room.topic.name if room and room.topic else ''
    if request.method == 'POST':
        data = request.POST.copy()
        data.setdefault('capacity', form.instance.capacity)
        topic_name = data.get('topic', '').strip()
        form = RoomForm(data, instance=room)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.host = request.user
            obj.topic = Topic.objects.get_or_create(name=topic_name)[0] if topic_name else None
            obj.save()
            return redirect('home')
    return render(request, 'base/room_form.html', {
        'form': form, 'room': room, 'topic_name': topic_name,
    })


@login_required(login_url='login')
def deleteRoom(request,pk):
    room=Room.objects.get(id=pk)
    if request.user!=room.host:
        return HttpResponse('Not allowed here')

    if request.method=='POST':
        room.delete()
        return redirect('home')
    return render(request,'base/delete.html',{'obj':room, 'room':room})

@login_required(login_url='login')
def deleteMessage(request,pk):
    message=Message.objects.get(id=pk)
    if request.user!=message.user:
        return HttpResponse('Not allowed here')

    if request.method=='POST':
        message.delete()
        return redirect('home')
    return render(request,'base/delete.html',{'obj':message})

@login_required(login_url='login')
def updateUser(request):
    user=request.user
    form=UserForm(instance=user)
    if request.method =='POST':
        form=UserForm(request.POST,request.FILES,instance=user)
        if form.is_valid():
            form.save()
            return redirect('user-profile',pk=user.id)

    context={'form':form}
    return render(request,'base/update-user.html',context)

def topicsPage(request):
    return render(request, 'base/topics.html')


def activityPage(request):
    room_messages=Message.objects.all()
    context={'room_messages':room_messages}
    return render(request,'base/activity.html',context)
