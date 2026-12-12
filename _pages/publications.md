---
layout: violet-publications
title: "Publications"
permalink: /publications/
---
{% capture publication_records %}{% include publications-records.md %}{% endcapture %}
{% assign publication_sections = publication_records | split: '## Book Chapter' %}
<section class="peer-reviewed">{{ publication_sections[0] | markdownify }}</section>
{% capture other_records %}## Book Chapter{{ publication_sections[1] }}{% endcapture %}
<div class="other-publications">{{ other_records | markdownify }}</div>
