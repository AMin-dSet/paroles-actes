from decouvrir_flux import parse_robots, robots_allows

ROBOTS = """
User-agent: *
Disallow: */feed
Disallow: /prive/
Allow: /prive/rss.xml
Disallow: /*.json$

User-agent: GPTBot
Disallow: /
"""


def test_robots_wildcards_and_longest_match():
    g = parse_robots(ROBOTS)
    assert not robots_allows(g, "https://x.fr/politique/feed")
    assert not robots_allows(g, "https://x.fr/prive/page")
    assert robots_allows(g, "https://x.fr/prive/rss.xml")
    assert not robots_allows(g, "https://x.fr/data.json")
    assert robots_allows(g, "https://x.fr/data.json?x=1")
    assert robots_allows(g, "https://x.fr/rss/une.xml")


def test_robots_specific_agent_group():
    g = parse_robots("User-agent: paroles-actes\nDisallow: /\n\nUser-agent: *\nAllow: /\n")
    assert not robots_allows(g, "https://x.fr/rss.xml")
