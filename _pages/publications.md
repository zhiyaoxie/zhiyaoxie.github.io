---
layout: violet-publications
title: "Publications"
permalink: /publications/
---
{% capture publication_records %}{% include publications-records.md %}{% endcapture %}
{% assign pre_and_rest = publication_records | split: '## Peer-reviewed publications' %}
{% assign peer_and_after = pre_and_rest[1] | split: '## Book Chapter' %}
{% if pre_and_rest[0] != '' %}
<div class="other-publications">{{ pre_and_rest[0] | markdownify }}</div>
{% endif %}
<section class="peer-reviewed">{{ '## Peer-reviewed publications' | append: peer_and_after[0] | markdownify }}</section>
{% capture other_records %}## Book Chapter{{ peer_and_after[1] }}{% endcapture %}
<div class="other-publications">{{ other_records | markdownify }}</div>
