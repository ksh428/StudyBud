from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from base.models import Room
from .serializers import HyperlinkedRoomSerializer


class IsRoomHost(BasePermission):
    message = 'Only the room host may modify this room.'

    def has_object_permission(self, request, view, obj):
        return obj.host_id == request.user.id


@api_view(['GET'])
@permission_classes([AllowAny])
def getRoutes(request):
    routes = [
        'GET /api', #home
        'GET /api/rooms', #gives JSON array of all the rooms in out db
        'POST /api/rooms',
        'GET /api/rooms/:id', #get a particular room
        'PUT/PATCH/DELETE /api/rooms/:id',
    ]
    return Response(routes)


class RoomList(generics.ListCreateAPIView):
    queryset = Room.objects.select_related('host', 'topic').prefetch_related('participants')
    serializer_class = HyperlinkedRoomSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(host=self.request.user)


class RoomDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Room.objects.select_related('host', 'topic').prefetch_related('participants')
    serializer_class = HyperlinkedRoomSerializer

    def get_permissions(self):
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            return [IsAuthenticated(), IsRoomHost()]
        return super().get_permissions()