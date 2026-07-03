{% load for_agents %}

# Events

## Upcoming Events

{% if upcoming_events %}{% for event in upcoming_events %}- [{{ event.title }}]({{ event.get_absolute_url|absolute_url:request }}) - {{ event.start_date|date:"N j, Y" }}{% if event.is_multiday %} - {{ event.end_date|date:"N j, Y" }}{% endif %}{% if event.location_display != "Online" %} - {{ event.location_display }}{% endif %}
{% endfor %}{% else %}No upcoming events at the moment.
{% endif %}
{% if past_events %}
## Past Events

{% for event in past_events %}- [{{ event.title }}]({{ event.get_absolute_url|absolute_url:request }}) - {{ event.start_date|date:"N j, Y" }}
{% endfor %}{% endif %}
