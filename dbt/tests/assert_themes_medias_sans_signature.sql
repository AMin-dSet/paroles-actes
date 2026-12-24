-- An outlet that only signs its summaries ("ce lundi sur CNews") must not be counted in
-- the theme "médias": each article kept there names a channel or the sector otherwise.
select media_id, url, texte_comparable
from {{ ref('int_presse__articles_themes') }}
where theme_id = 'medias'
    and regexp_matches(texte_comparable, '\bsur cnews\b')
    and len(regexp_extract_all(texte_comparable, '\b(cnews|c8|arcom|audiovisuel public|bollore|pluralisme|france televisions|radio france)\b')) < 2
