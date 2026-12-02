{% load for_agents %}

# {{ post.title }}

{% if post.published_at %}- Date: {{ post.published_at|date:"N j, Y" }}
{% endif %}{% if post.author %}- Author: {{ post.author.get_full_name|default:post.author.username }}
{% endif %}
{% if post.content %}{{ post.content|safe }}

{% endif %}{% if public_videos %}## Videos

{% for rel in public_videos %}- [{{ rel.video.title }}]({{ rel.video.url }})
{% endfor %}
{% endif %}{% if public_files %}## Attachments

{% for f in public_files %}- [{{ f.display_name }}]({{ f.url|absolute_url:request }})
{% endfor %}
{% endif %}
