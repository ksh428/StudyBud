from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import connection, connections
from django.test import Client, TransactionTestCase, skipUnlessDBFeature

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Message, Room, Topic, User


class RoomAPIPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.topic = Topic.objects.create(name='Python')
        self.host = User.objects.create_user(
            username='room-host',
            email='host@example.com',
            password='test-password',
            name='Host Name',
        )
        self.participant = User.objects.create_user(
            username='room-participant',
            email='participant@example.com',
            password='test-password',
            name='Participant Name',
        )
        self.room = Room.objects.create(
            name='Python help',
            topic=self.topic,
            host=self.host,
        )
        self.room.participants.add(self.participant)

    def test_room_forms_with_session_and_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.host)
        page = client.get('/create-room')
        self.assertContains(page, 'method: "POST"')
        self.assertEqual(client.post('/api/rooms/', {'name': 'Blocked'}).status_code, 403)
        headers = {'HTTP_X_CSRFTOKEN': client.cookies['csrftoken'].value}
        created = client.post('/api/rooms/', {'name': 'New', 'topic': 'Python'}, **headers)
        self.assertEqual(created.status_code, 201)
        room = Room.objects.get(name='New')
        endpoint = f'/api/rooms/{room.pk}/'
        self.assertContains(client.get(f'/room/{room.pk}/'), f'requestRoom("{endpoint}")')
        self.assertContains(client.get(f'/update-room/{room.pk}/'), 'method: "PATCH"')
        self.assertEqual(client.patch(endpoint, {'description': 'Updated'}, **headers).status_code, 200)
        self.assertEqual(client.get(endpoint).data['description'], 'Updated')
        self.assertContains(client.get(f'/delete-room/{room.pk}/'), 'method: "DELETE"')
        message = Message.objects.create(room=room, user=self.host, body='Hello')
        self.assertNotContains(client.get(f'/delete-message/{message.pk}/'), 'bindRoomForm')
        self.assertEqual(client.delete(endpoint, **headers).status_code, 204)
        self.assertFalse(Room.objects.filter(pk=room.pk).exists())

    def test_anonymous_can_list_rooms(self):
        response = self.client.get('/api/rooms/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['url'],
            'http://testserver/api/rooms/{}/'.format(self.room.pk),
        )
        self.assertEqual(
            response.data['results'][0]['host'],
            {'id': self.host.pk, 'username': 'room-host', 'name': 'Host Name'},
        )
        self.assertEqual(response.data['results'][0]['participant_count'], 1)
        self.assertEqual(response.data['results'][0]['topic'], 'Python')

    def test_anonymous_can_retrieve_a_room(self):
        response = self.client.get('/api/rooms/{}/'.format(self.room.pk))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['name'], self.room.name)

    def test_room_timestamp_does_not_repeat_days(self):
        Room.objects.filter(pk=self.room.pk).update(
            created=timezone.now() - timedelta(days=5),
        )

        response = self.client.get('/api/rooms/')
        content = response.data['results'][0]['age'].replace('\xa0', ' ')

        self.assertIn('5 days ago', content)
        self.assertNotIn('5 days days ago', content)

    def test_anonymous_cannot_write_to_room_api(self):
        response = self.client.post('/api/rooms/', {})

        self.assertEqual(response.status_code, 403)

    def test_logout_requires_post(self):
        self.client.force_login(self.host)

        response = self.client.get('/logout/')

        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_logout_post_clears_the_current_session(self):
        self.client.force_login(self.host)

        response = self.client.post('/logout/')

        self.assertRedirects(response, '/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_authenticated_navbar_renders_logout_form(self):
        self.client.force_login(self.host)

        response = self.client.get('/')

        self.assertContains(response, 'action="/logout/" method="POST"')
        self.assertContains(response, 'class="header__logout"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_update_profile_back_link_uses_the_users_profile_route(self):
        self.client.force_login(self.host)

        response = self.client.get('/update-user/')

        self.assertContains(
            response,
            'href="/profile/{}/"'.format(self.host.pk),
        )

    def test_updated_bio_is_saved_and_displayed_on_profile(self):
        self.client.force_login(self.host)

        response = self.client.post(
            '/update-user/',
            {
                'name': self.host.name,
                'username': self.host.username,
                'email': self.host.email,
                'bio': 'Updated bio from the profile form.',
            },
        )

        self.assertRedirects(response, '/profile/{}/'.format(self.host.pk))
        self.host.refresh_from_db()
        self.assertEqual(self.host.bio, 'Updated bio from the profile form.')
        self.assertContains(
            self.client.get('/profile/{}/'.format(self.host.pk)),
            'Updated bio from the profile form.',
        )

    def test_authenticated_user_can_create_room_and_cannot_set_host(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.post(
            '/api/rooms/',
            {
                'name': 'Django help',
                'topic': 'Django',
                'description': 'Questions about Django',
                'host': self.host.pk,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        created_room = Room.objects.get(name='Django help')
        self.assertEqual(created_room.host, self.participant)
        self.assertEqual(created_room.topic.name, 'Django')

    def test_only_room_host_can_update_room(self):
        self.client.force_authenticate(user=self.participant)
        response = self.client.patch(
            '/api/rooms/{}/'.format(self.room.pk),
            {'name': 'Changed by another user'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, 'Python help')

        self.client.force_authenticate(user=self.host)
        response = self.client.patch(
            '/api/rooms/{}/'.format(self.room.pk),
            {'name': 'Updated by host'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, 'Updated by host')

    def test_only_room_host_can_delete_room(self):
        self.client.force_authenticate(user=self.participant)
        response = self.client.delete('/api/rooms/{}/'.format(self.room.pk))

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

        self.client.force_authenticate(user=self.host)
        response = self.client.delete('/api/rooms/{}/'.format(self.room.pk))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Room.objects.filter(pk=self.room.pk).exists())

    def test_authenticated_user_can_join_and_leave_a_room(self):
        self.client.force_login(self.host)

        response = self.client.get('/room/{}/'.format(self.room.pk))
        self.assertContains(response, 'Join Room')
        response = self.client.post(
            '/room/{}/membership/'.format(self.room.pk),
            {'action': 'join'},
        )
        self.assertRedirects(response, '/room/{}/'.format(self.room.pk))
        self.assertTrue(self.room.participants.filter(pk=self.host.pk).exists())

        response = self.client.get('/room/{}/'.format(self.room.pk))
        self.assertContains(response, 'Leave Room')
        response = self.client.post(
            '/room/{}/membership/'.format(self.room.pk),
            {'action': 'leave'},
        )
        self.assertRedirects(response, '/room/{}/'.format(self.room.pk))
        self.assertFalse(self.room.participants.filter(pk=self.host.pk).exists())

    def test_room_membership_requires_authentication(self):
        response = self.client.post(
            '/room/{}/membership/'.format(self.room.pk),
            {'action': 'join'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.room.participants.filter(pk=self.host.pk).exists())

    def test_nonparticipant_cannot_post_to_room(self):
        self.client.force_login(self.host)

        response = self.client.post(
            '/room/{}/'.format(self.room.pk),
            {'body': 'I should join first'},
        )

        self.assertRedirects(response, '/room/{}/'.format(self.room.pk))
        self.assertFalse(
            Message.objects.filter(room=self.room, user=self.host).exists(),
        )
        self.assertFalse(self.room.participants.filter(pk=self.host.pk).exists())

    def test_room_filters_and_pages(self):
        Room.objects.create(name='ABC', host=self.host, description='Python', topic=self.topic)
        Room.objects.create(name='Other', host=self.participant)
        params = {'topic': self.topic.pk, 'ordering': 'name', 'page_size': 1, 'q': 'PYTHON'}
        page = self.client.get('/api/rooms/', params).data
        self.assertEqual(page['count'], 2)
        self.assertEqual(page['results'][0]['name'], 'ABC')
        self.assertTrue(page['next'])
        params['page'] = 2
        self.assertEqual(self.client.get('/api/rooms/', params).data['results'][0]['id'], self.room.pk)
        self.assertEqual(self.client.get('/api/rooms/?topic=bad').status_code, 400)
        self.assertEqual(self.client.get('/api/rooms/?ordering=host__email').status_code, 400)
        self.assertEqual(self.client.get('/api/rooms/?search=other').data['count'], 1)

    def test_topic_list_and_html(self):
        self.assertEqual(self.client.get('/api/topics/').data, [
            {'id': self.topic.pk, 'name': 'Python', 'room_count': 1}
        ])
        self.assertContains(self.client.get('/topics/'), '/api/topics/')
        home = self.client.get('/')
        self.assertContains(home, '/api/rooms/')
        self.assertNotContains(home, self.room.name)

    def test_capacity_edits_and_full_room(self):
        self.client.force_login(self.host)
        url = f'/api/rooms/{self.room.pk}/'
        self.assertEqual(self.client.patch(url, {'capacity': 0}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'capacity': 1}).status_code, 200)
        membership = f'/room/{self.room.pk}/membership/'
        self.assertContains(self.client.post(membership, {'action': 'join'}, follow=True), 'Room full')
        self.assertEqual(list(self.room.participants.all()), [self.participant])
        self.client.force_login(self.participant)
        self.client.post(membership, {'action': 'join'})
        self.assertEqual(self.room.participants.count(), 1)
        self.client.post(membership, {'action': 'leave'})
        self.assertEqual(self.room.participants.count(), 0)

    def test_cannot_shrink_below_membership(self):
        self.room.participants.add(self.host)
        self.client.force_login(self.host)
        response = self.client.patch(f'/api/rooms/{self.room.pk}/', {'capacity': 1})
        self.assertEqual(response.status_code, 400)
        response = self.client.post(f'/update-room/{self.room.pk}/', {
            'capacity': 1, 'name': self.room.name, 'topic': self.topic.name,
        })
        self.assertContains(response, 'Capacity cannot be below')
        self.room.refresh_from_db()
        self.assertEqual(self.room.capacity, 100)


@skipUnlessDBFeature('has_select_for_update')
class RoomConcurrencyTests(TransactionTestCase):
    def test_two_requests_competing_for_one_place(self):
        room = Room.objects.create(name='Last seat', capacity=1)
        clients = [Client(), Client()]
        for i, client in enumerate(clients):
            user = User.objects.create_user(username=f'user{i}', email=f'{i}@example.org')
            client.force_login(user)

        ready = Barrier(2, timeout=10)

        def join(client):
            # Synchronize both transactions immediately before acquiring the room lock.
            def synchronize(execute, sql, params, many, context):
                if 'FOR UPDATE' in sql and 'base_room' in sql:
                    ready.wait()
                return execute(sql, params, many, context)

            try:
                with connection.execute_wrapper(synchronize):
                    response = client.post(f'/room/{room.pk}/membership/', {'action': 'join'})
                return response.status_code, list(response.wsgi_request._messages)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(join, clients))
        self.assertEqual([code for code, _ in responses], [302, 302])
        self.assertEqual([str(m) for _, errors in responses for m in errors], ['This room is full.'])
        self.assertEqual(room.participants.count(), 1)
