from django.urls import reverse
from django.utils.timesince import timesince
from rest_framework import serializers
from base.models import Room, Topic, User


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'name')


class HyperlinkedRoomSerializer(serializers.HyperlinkedModelSerializer):
    host = UserSummarySerializer(read_only=True)
    topic = serializers.CharField(max_length=200, required=False, allow_null=True)
    participants = UserSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Room
        fields = '__all__'
        extra_kwargs = {
            'url': {'view_name': 'room-detail'},
        }

    def validate_capacity(self, value):
        if self.instance and value < self.instance.participants.count():
            raise serializers.ValidationError("Capacity cannot be below the current participant count.")
        return value

    def create(self, validated_data):
        topic_name = validated_data.pop('topic', None)
        topic = Topic.objects.get_or_create(name=topic_name)[0] if topic_name else None
        return Room.objects.create(topic=topic, **validated_data)

    def update(self, instance, validated_data):
        if 'topic' in validated_data:
            topic_name = validated_data.pop('topic')
            instance.topic = (
                Topic.objects.get_or_create(name=topic_name)[0]
                if topic_name
                else None
            )
        return super().update(instance, validated_data)


class TopicSerializer(serializers.ModelSerializer):
    room_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Topic
        fields = ('id', 'name', 'room_count')


class RoomListSerializer(serializers.ModelSerializer):
    url = serializers.HyperlinkedIdentityField(view_name='room-detail')
    host = UserSummarySerializer(read_only=True)
    topic = serializers.StringRelatedField()
    participant_count = serializers.IntegerField()
    page_url = serializers.SerializerMethodField()
    host_url = serializers.SerializerMethodField()
    avatar = serializers.ImageField(source='host.avatar', default=None)
    age = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = ('id', 'url', 'page_url', 'name', 'description', 'topic', 'host',
                  'host_url', 'avatar', 'participant_count', 'capacity', 'created', 'updated', 'age')

    def get_page_url(self, room):
        return reverse('room', args=[room.pk])

    def get_host_url(self, room):
        if room.host_id:
            return reverse('user-profile', args=[room.host_id])

    def get_age(self, room):
        return f'{timesince(room.created)} ago'
