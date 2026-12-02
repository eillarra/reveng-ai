{% load for_agents %}

# Blog

{% for post in posts %}- [{{ post.title }}]({{ post.get_absolute_url|absolute_url:request }}){% if post.published_at %} - {{ post.published_at|date:"N j, Y" }}{% endif %}{% if post.author %} - {{ post.author.get_full_name|default:post.author.username }}{% endif %}
{% empty %}No posts published yet.
{% endfor %}
