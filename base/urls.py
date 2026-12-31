from django.contrib import admin
from django.urls import path
from . import views

urlpatterns = [
    path('',views.home,name="home"),
    path('room/<int:pk>/',views.room,name="room"),
    path('room/<int:pk>/membership/',views.roomMembership,name="room-membership"),
    path('profile/<int:pk>/',views.userProfile,name="user-profile"),
    path('create-room',views.createRoom,name="create-room"),
    path('update-room/<int:pk>/',views.updateRoom,name="update-room"),
    path('delete-room/<int:pk>/',views.deleteRoom,name="delete-room"),
    path('login/',views.loginPage,name="login"),
    path('logout/',views.logoutuser,name="logout"),
    path('register/',views.registeruser,name="register"),
    path('delete-message/<int:pk>/',views.deleteMessage,name="delete-message"),
    path('update-user/',views.updateUser,name="update-user"),
    path('topics/',views.topicsPage,name="topics"),
    path('activity/',views.activityPage,name="activity"),
]


