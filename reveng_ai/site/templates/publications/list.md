{% load for_agents %}

# Publications

{% if own_publications %}## RevEngAI Publications

{% for pub in own_publications %}- **{{ pub.title }}**{% if pub.year %} ({{ pub.year }}){% endif %} - {{ pub.authors }}{% if pub.venue %} - {{ pub.venue }}{% endif %}{% if pub.doi_url %} - [DOI]({{ pub.doi_url }}){% elif pub.url %} - [Full text]({{ pub.url }}){% endif %}
{% endfor %}{% endif %}{% if external_publications %}## Related Publications

{% for pub in external_publications %}- **{{ pub.title }}**{% if pub.year %} ({{ pub.year }}){% endif %} - {{ pub.authors }}{% if pub.venue %} - {{ pub.venue }}{% endif %}{% if pub.doi_url %} - [DOI]({{ pub.doi_url }}){% elif pub.url %} - [Full text]({{ pub.url }}){% endif %}
{% endfor %}{% endif %}{% if not own_publications and not external_publications %}No publications listed yet.
{% endif %}
