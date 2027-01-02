from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Count, Q
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from base.models import Room, Topic
from .serializers import TopicSerializer, RoomListSerializer
from .serializers import HyperlinkedRoomSerializer


class IsRoomHost(BasePermission):
    message = 'Only the room host may modify this room.'

    def has_object_permission(self, request, view, obj):
        return obj.host_id == request.user.id


@api_view(['GET'])
@permission_classes([AllowAny])
def getRoutes(request):
    return Response([
        'GET /api/',
        'GET, POST /api/rooms/',
        'GET, PUT, PATCH, DELETE /api/rooms/:id/',
        'GET /api/topics/',
    ])


class RoomPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class RoomList(generics.ListCreateAPIView):
    pagination_class = RoomPagination
    serializer_class = HyperlinkedRoomSerializer

    def get_serializer_class(self):
        return self.serializer_class if self.request.method == 'POST' else RoomListSerializer

    def get_queryset(self):
        params = self.request.query_params
        rooms = Room.objects.select_related('host', 'topic')
        search = (params.get('q') or params.get('search', '')).strip()
        if search:
            rooms = rooms.filter(Q(name__icontains=search) | Q(description__icontains=search)
                                 | Q(topic__name__icontains=search))
        for field in ('topic', 'host'):
            value = params.get(field)
            if value:
                if not value.isdecimal() or len(value) > 19 or not 0 < int(value) < 2**63:
                    raise ValidationError({field: 'Expected a positive ID.'})
                rooms = rooms.filter(**{field + '_id': int(value)})
        ordering = params.get('ordering', '-updated')
        if ordering.removeprefix('-') not in ('created', 'updated', 'name', 'participant_count'):
            raise ValidationError({'ordering': 'Use created, updated, name or participant_count with optional - prefix.'})
        return rooms.annotate(participant_count=Count('participants')).order_by(ordering, 'pk')

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(host=self.request.user)


class RoomDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Room.objects.select_related('host', 'topic').prefetch_related('participants')
    serializer_class = HyperlinkedRoomSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        # Both PUT and PATCH enter here before DRF fetches and validates the room.
        return super().update(request, *args, **kwargs)

    def get_queryset(self):
        if self.request.method in ('PUT', 'PATCH'):
            return Room.objects.select_for_update()
        return super().get_queryset()

    def get_permissions(self):
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            return [IsAuthenticated(), IsRoomHost()]
        return super().get_permissions()

class TopicList(generics.ListAPIView):
    serializer_class = TopicSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        query = self.request.query_params.get('q', '').strip()
        return Topic.objects.filter(name__icontains=query).annotate(
            room_count=Count('room')
        ).order_by('name', 'pk')
