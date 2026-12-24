{# Text of a press item on which outlets are compared: title and the first
   longueur_resume_comparable characters of the summary, normalised. Feeds differ
   widely in summary length (LCP syndicates the whole article): without this cut, an
   outlet with long summaries would mention every theme and everyone more often. #}
{% macro texte_presse_comparable(titre, resume) -%}
{{ normaliser_texte("coalesce(" ~ titre ~ ", '')") }} || ' | '
|| left({{ normaliser_texte("coalesce(" ~ resume ~ ", '')") }}, {{ var('longueur_resume_comparable', 200) }})
{%- endmacro %}
