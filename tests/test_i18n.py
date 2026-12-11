"""Languages EN / RU / KZ (features/i18n.py): ?lang=ru|kk|en switches the language and the site remembers it."""
from flask import render_template_string

import app as crm_app
from conftest import count
from features import i18n


def page(client, url):
    return client.get(url).get_data(as_text=True)


def test_english_is_the_default(client):
    html = page(client, "/")
    assert '<html lang="en">' in html
    assert "New order" in html
    assert "Новый заказ" not in html


def test_russian_is_remembered(client):
    html = page(client, "/?lang=ru")
    assert '<html lang="ru">' in html
    assert "Новый заказ" in html
    html = page(client, "/orders")                 # no ?lang= now: the session keeps Russian
    assert '<html lang="ru">' in html
    assert "Заказы" in html


def test_kazakh(client):
    html = page(client, "/?lang=kk")
    assert '<html lang="kk">' in html
    assert "Жаңа тапсырыс" in html


def test_back_to_english(client):
    page(client, "/?lang=ru")
    html = page(client, "/?lang=en")
    assert '<html lang="en">' in html
    assert "New order" in html


def test_unknown_language_is_ignored(client):
    html = page(client, "/?lang=xx")
    assert '<html lang="en">' in html
    page(client, "/?lang=ru")
    assert '<html lang="ru">' in page(client, "/?lang=<script>")


def test_menu_of_other_parts_is_translated(client):
    """The menu names come from NAV of every part of the team; they are translated without changing those files."""
    html = page(client, "/?lang=ru")
    assert "Склад" in html and "Клиенты" in html
    html = page(client, "/?lang=kk")
    assert "Қойма" in html


def test_switch_has_three_languages_and_keeps_the_page(client):
    html = page(client, "/orders?lang=ru")
    for code in ("en", "ru", "kk"):
        assert f'hreflang="{code}"' in html
    assert 'href="/orders?lang=kk"' in html


def test_order_status_is_translated(client):
    first = count("SELECT MIN(order_id) FROM orders")
    html = page(client, f"/orders/{first}?lang=ru")
    statuses = [ru for en, (ru, kk) in i18n.WORDS.items() if en in ("New", "Paid", "Delivered", "Cancelled")]
    assert any(s in html for s in statuses)


def test_login_page_is_translated_without_login(client, monkeypatch):
    monkeypatch.setitem(crm_app.app.config, "DEMO_MODE", False)      # the real site: a login is needed
    html = page(client, "/login?lang=kk")
    assert '<html lang="kk">' in html
    assert "Кіру" in html


def test_every_word_has_russian_and_kazakh():
    for english, words in i18n.WORDS.items():
        assert len(words) == 2, english
        if not english.startswith("hero_"):          # the title is cut in 3 parts; word order differs, so a part may be empty
            assert all(w.strip() for w in words), english


def test_values_in_a_text_are_escaped(client):
    """A client name like <b>x</b> inside a translated text must stay plain text, also in texts with our own HTML."""
    with crm_app.app.test_request_context("/?lang=ru"):
        crm_app.app.preprocess_request()
        out = render_template_string("{{ tr('+ One more order for {name}', name=n) }}", n="<b>x</b>")
        assert "Ещё один заказ" in out and "<b>" not in out and "&lt;b&gt;" in out
        out = str(i18n.translate("Order for <strong>{name}</strong>", name="<b>x</b>"))
        assert "<strong>" in out and "<b>" not in out


def test_english_fallback_without_i18n():
    """app.py has its own tr(): if features/i18n.py is missing, the pages still show English."""
    assert crm_app.english("hero_grad") == "new business"
    assert crm_app.english("Hello {name}", name="Aru") == "Hello Aru"


def test_public_site_does_not_show_the_demo_password(client, monkeypatch):
    """On the internet (SITE_URL=https://...) the sample passwords were changed: no hint "demo1234" on the login pages."""
    monkeypatch.setitem(crm_app.app.config, "DEMO_MODE", False)
    assert "demo1234" in page(client, "/login")                      # a local copy: the hint is there
    assert "demo1234" in page(client, "/warehouse/login")
    monkeypatch.setitem(crm_app.app.config, "PUBLIC_SITE", True)
    for url in ("/login", "/login?lang=ru", "/warehouse/login"):
        html = page(client, url)
        assert 'type="password"' in html                               # the page itself is there
        assert "demo1234" not in html


def test_hero_and_more_menu_in_three_languages(client):
    """The home title says "a new business" and the menu with the team pages is called "More"."""
    for lang, hero, menu in (("en", 'A CRM for a <span class="grad">new business</span>', "More"),
                             ("ru", 'CRM для <span class="grad">начинающего бизнеса</span>', "Ещё"),
                             ("kk", '<span class="grad">Жаңа бастаған бизнеске</span> арналған CRM', "Тағы")):
        page = client.get(f"/?lang={lang}").get_data(as_text=True)
        assert hero in page, lang
        summary = page[page.index('<details class="nav-more'):][:600] if '<details class="nav-more' in page else page
        assert f"{menu} " in summary and "Команда <" not in summary, lang


def test_static_files_have_a_version(client):
    """style.css and app.js get ?v=...: after an update the browser does not keep an old copy."""
    page = client.get("/login").get_data(as_text=True)
    assert "/static/style.css?v=" in page and "/static/app.js?v=" in page
