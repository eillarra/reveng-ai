{% load for_agents %}

# {{ contents.reveng_ai.name|default:"RevEngAI" }}

{% if contents.reveng_ai.summary %}{{ contents.reveng_ai.summary }}

{% endif %}{% if contents.reveng_ai.description %}{{ contents.reveng_ai.description|safe }}

{% endif %}{% if contents.homepage.intro %}{{ contents.homepage.intro|safe }}

{% endif %}{% if upcoming_event %}## Upcoming Event

- Title: [{{ upcoming_event.title }}]({{ upcoming_event.get_absolute_url|absolute_url:request }})
- Date: {{ upcoming_event.start_date|date:"N j, Y" }}{% if upcoming_event.is_multiday %} - {{ upcoming_event.end_date|date:"N j, Y" }}{% endif %}
  {% if upcoming_event.location_display != "Online" %}- Location: {{ upcoming_event.location_display }}
  {% endif %}{% if upcoming_event.summary %}
{{ upcoming_event.summary }}
{% endif %}
{% endif %}
