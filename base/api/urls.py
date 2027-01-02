from django.urls import path
from . import views

urlpatterns=[
    path('',views.getRoutes),
    path('topics/', views.TopicList.as_view(), name='topic-list'),
    path('rooms/', views.RoomList.as_view(), name='room-list'),
    path('rooms/<int:pk>/',views.RoomDetail.as_view(),name='room-detail'),
]
