{% load for_agents %}

# {{ event.title }}

- Date: {{ event.start_date|date:"N j, Y" }}{% if event.is_multiday %} - {{ event.end_date|date:"N j, Y" }}{% endif %}
  {% if event.location_display != "Online" %}- Location: {{ event.location_display }}
{% endif %}
{% if event.summary %}{{ event.summary }}

{% endif %}{% if event.description %}{{ event.description|safe }}

{% endif %}{% if sessions %}## Programme

{% for session in sessions %}### {{ session.title }}

- Time: {{ session.start_at|date:"H:i" }} - {{ session.end_at|date:"H:i" }}{% if session.is_optional %}
- Optional session
  {% endif %}{% if session.is_private %}
- Invitation only
{% endif %}
{% if session.program %}{{ session.program|safe }}

{% endif %}{% if session.visible_files %}Files:
{% for file in session.visible_files %}- [{{ file.display_name }}]({{ file.programme_url|absolute_url:request }}){% if file.is_public %} (Public){% endif %}
{% endfor %}
{% endif %}{% endfor %}{% endif %}
{% if not event.is_external %}
## Registration

{% if event.is_registration_open %}{% if event.is_full %}This event is currently full. You can still register to be placed on the waiting list.
{% elif event.available_spots != None %}{{ event.available_spots }} spot{{ event.available_spots|pluralize }} remaining.
{% endif %}{% if not event.is_free %}Registration fee: {{ event.current_regular_fee }} {{ event.fees.currency }}{% if event.current_student_fee > 0 %} ({{ event.current_student_fee }} {{ event.fees.currency }} for students){% endif %}{% if event.early_bird_prices_apply %} - Early-bird price until {{ event.fees.early_deadline|date:"N j, Y" }}{% endif %}
{% endif %}{% url 'registration_create' uuid=event.uuid as registration_url %}[Register]({{ registration_url|absolute_url:request }})
{% else %}Registration for this event is closed.
{% endif %}{% endif %}
{% if event.is_external %}[Visit event page]({{ event.external_url|absolute_url:request }})
{% endif %}
{% if event.place %}
## Venue

**{{ event.place.name }}**
{% if event.place.address %}
{{ event.place.address }}
{% endif %}{% if event.place.postal_code or event.place.city %}
{{ event.place.postal_code }} {{ event.place.city }}
{% endif %}{% if event.place.country %}
{{ event.place.country }}
{% endif %}{% if event.place.description %}
{{ event.place.description|safe }}
{% endif %}{% endif %}
