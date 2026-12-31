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
