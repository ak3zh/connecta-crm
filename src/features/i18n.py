"""Multi-language – Akezhan: the site in English, Russian and Kazakh.

How it works:
  - the switch EN / RU / KZ in the header is a link with ?lang=ru (or en, kk) to the same page;
  - the choice is kept in the session, so the next pages open in the same language;
  - templates write {{ tr("New order") }}: tr() finds the English text in WORDS and gives the translation;
    a text that is not in WORDS stays in English, so a page never breaks;
  - tr("+ One more order for {name}", name=...) fills {name} after the translation (word order differs in Kazakh).
The menu labels of every part of the team (NAV in features/*.py) are translated here too,
so the files of the team do not need to change.
"""
from flask import Blueprint, request, session
from markupsafe import Markup

bp = Blueprint("i18n", __name__)

LANGUAGES = [("en", "EN", "English"), ("ru", "RU", "Русский"), ("kk", "KZ", "Қазақша")]   # code, button, name in the list
CODES = {code for code, _, _ in LANGUAGES}

# English text: (Russian, Kazakh)
WORDS = {
    # menu and header
    "Home": ("Главная", "Басты бет"),
    "New order": ("Новый заказ", "Жаңа тапсырыс"),
    "Orders": ("Заказы", "Тапсырыстар"),
    "Tables": ("Таблицы", "Кестелер"),
    "Database": ("База данных", "Дерекқор"),
    "Team": ("Команда", "Команда"),
    "More": ("Ещё", "Тағы"),               # the menu with the team pages (base.html)
    "Project team": ("Команда проекта", "Жоба командасы"),
    "My orders": ("Мои заказы", "Менің тапсырыстарым"),
    "Audit": ("Аудит", "Аудит"),
    "Invite": ("Пригласить", "Шақыру"),
    "Backups": ("Бэкапы", "Сақтық көшірмелер"),
    "My businesses": ("Мои бизнесы", "Менің бизнестерім"),
    "My account": ("Мой кабинет", "Жеке кабинет"),
    "DB check": ("Проверка БД", "Дерекқорды тексеру"),
    "Mail": ("Почта", "Пошта"),
    "Clients": ("Клиенты", "Клиенттер"),
    "Tasks": ("Задачи", "Тапсырмалар"),
    "Add client": ("Добавить клиента", "Клиент қосу"),
    "Reports": ("Отчёты", "Есептер"),
    "Order history": ("История заказов", "Тапсырыстар тарихы"),
    "Bans": ("Баны", "Бұғаттаулар"),
    "Warehouse": ("Склад", "Қойма"),
    "Language": ("Язык", "Тіл"),
    "Light / dark theme": ("Светлая / тёмная тема", "Жарық / қараңғы тақырып"),
    "Log in": ("Войти", "Кіру"),
    "New employee? Ask the owner for an invitation": ("Новый сотрудник? Попросите владельца прислать приглашение",
                                                      "Жаңа қызметкерсіз бе? Иесінен шақыру сұраңыз"),
    "A warehouse account comes from the owner": ("Аккаунт склада выдаёт владелец", "Қойма аккаунтын иесі береді"),
    "There is no open registration: nobody can make himself a storekeeper.": (
        "Открытой регистрации нет: стать кладовщиком самому нельзя.",
        "Ашық тіркелу жоқ: өз бетіңізше қоймашы бола алмайсыз."),
    "Ask the owner (Admin) of your business to invite you: Invite → role Warehouse. You get an e-mail with a link, "
    "confirm it and choose your password.": (
        "Попросите владельца (Admin) вашего бизнеса пригласить вас: «Пригласить» → роль Warehouse. Вам придёт письмо "
        "со ссылкой: подтвердите e-mail и придумайте пароль.",
        "Бизнесіңіздің иесінен (Admin) шақыру сұраңыз: «Шақыру» → Warehouse рөлі. Сізге сілтемесі бар хат келеді: "
        "e-mail-ді растап, құпиясөз ойлап табыңыз."),
    "Log out": ("Выйти", "Шығу"),
    "Switch": ("Сменить", "Ауыстыру"),
    "The business you work in now": ("Бизнес, в котором вы работаете сейчас", "Қазір жұмыс істейтін бизнесіңіз"),
    "Change my password": ("Сменить пароль", "Құпиясөзді өзгерту"),
    "Reset demo data": ("Сбросить демо-данные", "Демо деректерді қайта құру"),
    # home
    "hero_before": ("CRM для ", ""),
    "hero_grad": ("начинающего бизнеса", "Жаңа бастаған бизнеске"),
    "hero_after": ("", " арналған CRM"),
    "Clients, products, orders and tasks in one database.": (
        "Клиенты, товары, заказы и задачи в одной базе данных.",
        "Клиенттер, тауарлар, тапсырыстар мен тапсырмалар бір дерекқорда."),
    "Main action:": ("Главное действие:", "Негізгі әрекет:"),
    "a sales manager creates a new order for a client.": (
        "менеджер по продажам создаёт новый заказ для клиента.",
        "сату менеджері клиентке жаңа тапсырыс жасайды."),
    "Create a new order": ("Создать новый заказ", "Жаңа тапсырыс жасау"),
    "See the database": ("Посмотреть базу данных", "Дерекқорды көру"),
    "Getting started": ("Первые шаги", "Алғашқы қадамдар"),
    "Add the first client": ("Добавьте первого клиента", "Алғашқы клиентті қосыңыз"),
    "Add products to sell": ("Добавьте товары для продажи", "Сатуға тауарлар қосыңыз"),
    "Create the first order": ("Создайте первый заказ", "Алғашқы тапсырысты жасаңыз"),
    "Invite a person of your team": ("Пригласите человека из своей команды", "Командаңыздан адам шақырыңыз"),
    "Do it": ("Сделать", "Орындау"),
    "Products": ("Товары", "Тауарлар"),
    "Open tasks": ("Открытые задачи", "Ашық тапсырмалар"),
    "Orders by status": ("Заказы по статусам", "Мәртебе бойынша тапсырыстар"),
    "SQL used": ("Использованный SQL", "Қолданылған SQL"),
    "Open and overdue tasks": ("Открытые и просроченные задачи", "Ашық және мерзімі өткен тапсырмалар"),
    "Collapse": ("Свернуть", "Жию"),
    "Expand": ("Развернуть", "Ашу"),
    "TASKS joined with CLIENTS, so the manager sees who to call and the phone number.": (
        "TASKS соединена с CLIENTS, поэтому менеджер видит, кому звонить, и номер телефона.",
        "TASKS кестесі CLIENTS кестесімен біріктірілген, сондықтан менеджер кімге қоңырау шалу керегін "
        "және телефон нөмірін көреді."),
    "Task": ("Задача", "Тапсырма"),
    "Client": ("Клиент", "Клиент"),
    "Phone": ("Телефон", "Телефон"),
    "Status": ("Статус", "Мәртебе"),
    "All done!": ("Всё сделано!", "Бәрі орындалды!"),
    "No open tasks right now.": ("Сейчас нет открытых задач.", "Қазір ашық тапсырмалар жоқ."),
    # statuses (the value in the database stays in English)
    "New": ("Новый", "Жаңа"),
    "Paid": ("Оплачен", "Төленді"),
    "Delivered": ("Доставлен", "Жеткізілді"),
    "Cancelled": ("Отменён", "Бас тартылды"),
    "Open": ("Открыта", "Ашық"),
    "Done": ("Выполнена", "Орындалды"),
    "Overdue": ("Просрочена", "Мерзімі өтті"),
    # orders
    "Click an order to open it.": ("Нажмите на заказ, чтобы открыть его.", "Тапсырысты ашу үшін оны басыңыз."),
    "ORDERS joined with CLIENTS (client name) and USERS (manager name). Click an order to open it.": (
        "ORDERS соединена с CLIENTS (имя клиента) и USERS (имя менеджера). Нажмите на заказ, чтобы открыть его.",
        "ORDERS кестесі CLIENTS (клиент аты) және USERS (менеджер аты) кестелерімен біріктірілген. "
        "Ашу үшін тапсырысты басыңыз."),
    "Order ID": ("Номер заказа", "Тапсырыс нөмірі"),
    "Date": ("Дата", "Күні"),
    "Manager": ("Менеджер", "Менеджер"),
    "Total": ("Итого", "Барлығы"),
    "All": ("Все", "Барлығы"),
    "items: {n}": ("позиций: {n}", "позиция: {n}"),
    "delivery": ("доставка", "жеткізу"),
    "owes": ("долг", "қарыз"),
    "Sum of orders": ("Сумма заказов", "Тапсырыстар сомасы"),
    "Average order": ("Средний заказ", "Орташа тапсырыс"),
    "Owed by clients": ("Долги клиентов", "Клиенттердің қарызы"),
    "Search: number, client, manager": ("Поиск: номер, клиент, менеджер", "Іздеу: нөмір, клиент, менеджер"),
    "Found: {n}": ("Найдено: {n}", "Табылды: {n}"),
    "No orders with this status": ("Нет заказов с этим статусом", "Бұл мәртебедегі тапсырыстар жоқ"),
    "No orders yet": ("Заказов пока нет", "Әзірге тапсырыстар жоқ"),
    "Create the first one on the New order page.": ("Создайте первый на странице «Новый заказ».",
                                                    "Алғашқысын «Жаңа тапсырыс» бетінде жасаңыз."),
    # new order
    "main action": ("главное действие", "негізгі әрекет"),
    "Failed at:": ("Ошибка на шаге:", "Қате болған қадам:"),
    "Nothing was saved (ROLLBACK).": ("Ничего не сохранено (ROLLBACK).", "Ештеңе сақталмады (ROLLBACK)."),
    "Order": ("Заказ", "Тапсырыс"),
    "– choose client –": ("– выберите клиента –", "– клиентті таңдаңыз –"),
    "– choose manager –": ("– выберите менеджера –", "– менеджерді таңдаңыз –"),
    "– choose product –": ("– выберите товар –", "– тауарды таңдаңыз –"),
    "Order date": ("Дата заказа", "Тапсырыс күні"),
    "Delivery date": ("Дата доставки", "Жеткізу күні"),
    "stock": ("остаток", "қалдық"),
    "Quantity": ("Количество", "Саны"),
    "Remove this line": ("Удалить строку", "Жолды өшіру"),
    "+ Add line": ("+ Добавить строку", "+ Жол қосу"),
    "Total:": ("Итого:", "Барлығы:"),
    "Each line = 1 row in ORDER_ITEMS": ("Каждая строка = 1 запись в ORDER_ITEMS", "Әр жол = ORDER_ITEMS-тегі 1 жазба"),
    "Save order": ("Сохранить заказ", "Тапсырысты сақтау"),
    "Saving…": ("Сохраняем…", "Сақталуда…"),
    'What happens on "Save"': ("Что происходит при «Сохранить»", "«Сақтау» басқанда не болады"),
    "Everything runs in <strong>one transaction</strong>:": (
        "Всё выполняется в <strong>одной транзакции</strong>:", "Бәрі <strong>бір транзакцияда</strong> орындалады:"),
    "Python does <strong>not</strong> check stock or dates. The database CHECK rules do it:": (
        "Python <strong>не</strong> проверяет остаток и даты. Это делают правила CHECK в базе:",
        "Python қалдық пен күндерді <strong>тексермейді</strong>. Мұны дерекқордағы CHECK ережелері жасайды:"),
    "Try it: order 10 × Gift box (stock 8), or a delivery date before the order date. "
    "With 2 lines, if line 2 fails, line 1 is undone too.": (
        "Попробуйте: закажите 10 × Gift box (остаток 8) или поставьте дату доставки раньше даты заказа. "
        "Если в заказе 2 строки и вторая с ошибкой, первая тоже отменяется.",
        "Байқап көріңіз: 10 × Gift box тапсырыс беріңіз (қалдық 8) немесе жеткізу күнін тапсырыс күнінен ерте "
        "қойыңыз. 2 жол болса және 2-жол қате болса, 1-жол да болдырылмайды."),
    # order page
    "← All orders": ("← Все заказы", "← Барлық тапсырыстар"),
    "client card": ("карточка клиента", "клиент картасы"),
    "Order details": ("Детали заказа", "Тапсырыс мәліметтері"),
    "Change status": ("Изменить статус", "Мәртебені өзгерту"),
    "New → Paid → Delivered. New or Paid can also be Cancelled.": (
        "Новый → Оплачен → Доставлен. Новый или оплаченный заказ можно отменить.",
        "Жаңа → Төленді → Жеткізілді. Жаңа немесе төленген тапсырыстан бас тартуға болады."),
    "{status} is a final status: it cannot be changed.": (
        "{status} – окончательный статус, его нельзя изменить.",
        "{status} – соңғы мәртебе, оны өзгертуге болмайды."),
    "↻ Repeat this order": ("↻ Повторить этот заказ", "↻ Осы тапсырысты қайталау"),
    "Invoice (delivery note)": ("Накладная", "Жүкқұжат (накладная)"),
    "Download for Word (.docx)": ("Скачать для Word (.docx)", "Word үшін жүктеу (.docx)"),
    "Text file (.txt)": ("Текстовый файл (.txt)", "Мәтіндік файл (.txt)"),
    "What next?": ("Что дальше?", "Әрі қарай не істейміз?"),
    "+ Follow-up task": ("+ Задача: связаться ещё раз", "+ Қайта хабарласу тапсырмасы"),
    "+ One more order for {name}": ("+ Ещё один заказ для {name}", "+ {name} үшін тағы бір тапсырыс"),
    "Client card": ("Карточка клиента", "Клиент картасы"),
    "Connected records (foreign keys)": ("Связанные записи (внешние ключи)", "Байланысты жазбалар (сыртқы кілттер)"),
    "The order stores only the ID. The name and phone are stored once, in CLIENTS.": (
        "Заказ хранит только ID. Имя и телефон хранятся один раз, в CLIENTS.",
        "Тапсырыс тек ID сақтайды. Аты мен телефоны бір рет, CLIENTS кестесінде сақталады."),
    "Order lines": ("Строки заказа", "Тапсырыс жолдары"),
    "Product": ("Товар", "Тауар"),
    "Unit price": ("Цена за единицу", "Бірлік бағасы"),
    "Line total": ("Сумма строки", "Жол сомасы"),
    "Status history": ("История статусов", "Мәртебе тарихы"),
    "When": ("Когда", "Қашан"),
    "From": ("Было", "Бұрын"),
    "To": ("Стало", "Кейін"),
    "Who": ("Кто", "Кім"),
    "order created": ("заказ создан", "тапсырыс жасалды"),
    "(the client or demo mode: not a staff member)": ("(клиент или демо-режим: не сотрудник)",
                                                      "(клиент немесе демо режим: қызметкер емес)"),
    # login
    "Passwords are never saved. The database keeps only <code>password_hash</code>.": (
        "Пароли не сохраняются. База хранит только <code>password_hash</code>.",
        "Құпиясөздер сақталмайды. Дерекқорда тек <code>password_hash</code> сақталады."),
    "Demo password for every sample account:": ("Пароль всех демо-аккаунтов:", "Барлық демо аккаунттың құпиясөзі:"),
    "Administration (staff)": ("Администрация (сотрудники)", "Әкімшілік (қызметкерлер)"),
    "Email": ("E-mail", "E-mail"),
    "E-mail or phone": ("E-mail или телефон", "E-mail немесе телефон"),
    "Password": ("Пароль", "Құпиясөз"),
    "Log in as staff": ("Войти как сотрудник", "Қызметкер ретінде кіру"),
    "Forgot password?": ("Забыли пароль?", "Құпиясөзді ұмыттыңыз ба?"),
    "Phone or e-mail": ("Телефон или e-mail", "Телефон немесе e-mail"),
    "Log in as client": ("Войти как клиент", "Клиент ретінде кіру"),
    "Create an account": ("Создать аккаунт", "Аккаунт ашу"),
    "The phone and the e-mail are UNIQUE, so they find exactly one client.": (
        "Телефон и e-mail уникальны (UNIQUE), поэтому по ним находится ровно один клиент.",
        "Телефон мен e-mail бірегей (UNIQUE), сондықтан олар бойынша дәл бір клиент табылады."),
    "How the password is checked": ("Как проверяется пароль", "Құпиясөз қалай тексеріледі"),
    "A hash is one-way: from <code>scrypt:32768:8:1$salt$…</code> you cannot get the password back. "
    "The random salt makes the hash different even when two people use the same password.": (
        "Хэш односторонний: из <code>scrypt:32768:8:1$salt$…</code> нельзя получить пароль обратно. "
        "Случайная соль делает хэш разным, даже если у двух людей одинаковый пароль.",
        "Хэш бір бағытты: <code>scrypt:32768:8:1$salt$…</code> ішінен құпиясөзді қайта алу мүмкін емес. "
        "Кездейсоқ тұз (salt) екі адамның құпиясөзі бірдей болса да, хэшті әртүрлі етеді."),
    # Client debts (PAYMENTS): the Debts page and payments of an order
    "Debts": ("Долги", "Қарыздар"),
    "Client debts": ("Долги клиентов", "Клиенттердің қарыздары"),
    'Goods were delivered, but the client has not paid everything yet ("в долг"). The biggest debts come first. One click opens WhatsApp with a polite reminder.': (
        "Товар доставлен, но клиент ещё не оплатил всё («в долг»). Самые большие долги — сверху. Один клик открывает WhatsApp с вежливым напоминанием.",
        "Тауар жеткізілді, бірақ клиент әлі толық төлемеді («қарызға»). Ең үлкен қарыздар — жоғарыда. Бір басу WhatsApp-ты сыпайы еске салумен ашады."),
    "Owed to us in total": ("Всего нам должны", "Бізге барлығы қарыз"),
    "Clients with a debt": ("Клиентов с долгом", "Қарызы бар клиенттер"),
    "Orders not fully paid": ("Заказов оплачено не полностью", "Толық төленбеген тапсырыстар"),
    "Owes": ("Должен", "Қарызы"),
    "Oldest delivery": ("Самая старая доставка", "Ең ескі жеткізу"),
    "Reminder": ("Напоминание", "Еске салу"),
    "Red: the oldest unpaid delivery was more than 14 days ago. Open an order to record a payment (cash, Kaspi, bank transfer), also in parts.": (
        "Красный: самая старая неоплаченная доставка была больше 14 дней назад. Откройте заказ, чтобы записать оплату (наличные, Kaspi, перевод), можно частями.",
        "Қызыл: ең ескі төленбеген жеткізу 14 күннен бұрын болған. Төлемді жазу үшін тапсырысты ашыңыз (қолма-қол, Kaspi, аударым), бөлшектеп те болады."),
    "Nobody owes us": ("Никто нам не должен", "Бізге ешкім қарыз емес"),
    "Every delivered order is paid in full.": ("Все доставленные заказы оплачены полностью.", "Барлық жеткізілген тапсырыстар толық төленді."),
    "Paid so far": ("Уже оплачено", "Төленгені"),
    "Still owed": ("Осталось оплатить", "Төлеуге қалды"),
    "delivered on credit": ("доставлен в долг", "қарызға жеткізілді"),
    "on credit": ("в долг", "қарызға"),
    "Payments": ("Оплаты", "Төлемдер"),
    "Amount": ("Сумма", "Сома"),
    "Method": ("Способ", "Тәсіл"),
    "Recorded by": ("Кто записал", "Кім жазды"),
    "No payments yet.": ("Оплат пока нет.", "Әзірге төлем жоқ."),
    "Amount, ₸": ("Сумма, ₸", "Сома, ₸"),
    "Cash": ("Наличные", "Қолма-қол"),
    "Kaspi": ("Kaspi", "Kaspi"),
    "Bank transfer": ("Банковский перевод", "Банк аударымы"),
    "Paid button": ("Кнопка «Оплачен»", "«Төленді» батырмасы"),
    "Record a payment": ("Записать оплату", "Төлемді жазу"),
    "A client can pay in parts. The database does not let the payments be more than the order total.": (
        "Клиент может платить частями. База не даст записать оплат больше суммы заказа.",
        "Клиент бөлшектеп төлей алады. Дерекқор төлемдердің тапсырыс сомасынан асуына жол бермейді."),
    "New → Delivered = on credit: the client pays later (Client debts).": (
        "Новый → Доставлен = в долг: клиент заплатит позже (Долги клиентов).",
        "Жаңа → Жеткізілді = қарызға: клиент кейін төлейді (Клиенттердің қарыздары)."),
    # Database 3.0: ABC analysis, profit, for the accountant (VAT, CSV), what to buy (suppliers)
    "Sales report": ("Отчёт о продажах", "Сату есебі"),
    "ABC analysis": ("ABC-анализ", "ABC-талдау"),
    "Profit": ("Прибыль", "Пайда"),
    "For the accountant": ("Для бухгалтера", "Бухгалтерге"),
    "What to buy": ("Что докупить", "Не сатып алу керек"),
    "Sold": ("Продано", "Сатылды"),
    "Revenue": ("Выручка", "Түсім"),
    "Share": ("Доля", "Үлес"),
    "Running share": ("Накопленная доля", "Жинақталған үлес"),
    "give {p}% of the revenue": ("дают {p}% выручки", "түсімнің {p}%-ын береді"),
    "Sorted by revenue. A = the first products (clients) that give {a}% of the money – never let them run out, call these clients first. B = the next {b}%. C = the last {c}%: few sales, think twice before buying more.": (
        "Отсортировано по выручке. A — первые товары (клиенты), которые дают {a}% денег: их нельзя допускать до нуля на складе, этим клиентам звоним первыми. B — следующие {b}%. C — последние {c}%: продаж мало, прежде чем докупать, стоит подумать.",
        "Түсім бойынша сұрыпталған. A — ақшаның {a}%-ын беретін алғашқы тауарлар (клиенттер): қоймада таусылмауы керек, бұл клиенттерге бірінші қоңырау шаламыз. B — келесі {b}%. C — соңғы {c}%: сату аз, қосымша сатып алмас бұрын ойланған жөн."),
    "products": ("товаров", "тауар"),
    "clients": ("клиентов", "клиент"),
    "No sales in this period": ("Нет продаж за этот период", "Бұл кезеңде сату жоқ"),
    "Not sold at all in this period": ("Не продавались за этот период", "Бұл кезеңде мүлде сатылмағандар"),
    "{n} products are on the shelf but nobody bought them. Money that lies on the shelf:": (
        "{n} товаров лежат на складе, но их никто не купил. Деньги, которые лежат на полке:",
        "{n} тауар қоймада жатыр, бірақ оларды ешкім сатып алмады. Сөреде жатқан ақша:"),
    "stock × cost price": ("остаток × закупочная цена", "қалдық × сатып алу бағасы"),
    "In stock": ("На складе", "Қоймада"),
    "Cost price": ("Закупочная цена", "Сатып алу бағасы"),
    "On the shelf": ("На полке", "Сөреде"),
    "not known, the sale price is used": ("не указана, взята цена продажи", "көрсетілмеген, сату бағасы алынды"),
    "Every product in stock sold at least once.": ("Каждый товар на складе продавался хотя бы раз.", "Қоймадағы әр тауар кемінде бір рет сатылды."),
    "Revenue shows how much money came in; profit shows how much stays with us. Profit = sale price − cost price (what we pay the supplier), for every product sold. The cost price is the one saved now (What to buy page).": (
        "Выручка — сколько денег пришло; прибыль — сколько осталось у нас. Прибыль = цена продажи − закупочная цена (сколько платим поставщику), по каждому проданному товару. Берётся закупочная цена, сохранённая сейчас (страница «Что докупить»).",
        "Түсім — қанша ақша келді; пайда — бізде қанша қалды. Пайда = сату бағасы − сатып алу бағасы (жеткізушіге төлейтініміз), әр сатылған тауар бойынша. Қазір сақталған сатып алу бағасы алынады («Не сатып алу керек» беті)."),
    "Cost of the goods": ("Себестоимость товаров", "Тауарлардың өзіндік құны"),
    "Margin": ("Маржа", "Маржа"),
    "Not counted: {sum} of revenue from products without a cost price": (
        "Не учтено: {sum} выручки от товаров без закупочной цены", "Есептелмеді: сатып алу бағасы жоқ тауарлардан түскен {sum}"),
    "Add the cost price": ("Указать закупочную цену", "Сатып алу бағасын көрсету"),
    "Profit per product": ("Прибыль по товарам", "Тауарлар бойынша пайда"),
    "Cost": ("Себестоимость", "Өзіндік құны"),
    "The most profitable clients": ("Самые прибыльные клиенты", "Ең пайдалы клиенттер"),
    "Files for the accountant: they open in Excel (CSV, columns divided by \";\", Cyrillic letters work). Choose a month and download.": (
        "Файлы для бухгалтера: открываются в Excel (CSV, столбцы через «;», кириллица работает). Выберите месяц и скачайте.",
        "Бухгалтерге арналған файлдар: Excel-де ашылады (CSV, бағандар «;» арқылы, кирилл әріптері жұмыс істейді). Айды таңдап, жүктеп алыңыз."),
    "Month": ("Месяц", "Ай"),
    "Show": ("Показать", "Көрсету"),
    "Every order of {month}: client, BIN / IIN, manager, status, total, paid, still owed": (
        "Все заказы за {month}: клиент, БИН / ИИН, менеджер, статус, сумма, оплачено, долг",
        "{month} айының барлық тапсырыстары: клиент, БСН / ЖСН, менеджер, мәртебе, сома, төленді, қарыз"),
    "VAT": ("НДС", "ҚҚС"),
    "rows": ("строк", "жол"),
    "Download": ("Скачать", "Жүктеп алу"),
    "Money received in {month}: date, order, client, method (cash, Kaspi, transfer), amount.": (
        "Деньги, полученные за {month}: дата, заказ, клиент, способ (наличные, Kaspi, перевод), сумма.",
        "{month} айында түскен ақша: күні, тапсырыс, клиент, тәсіл (қолма-қол, Kaspi, аударым), сома."),
    "Who owes us money today (not only this month): client, phone, orders, sum.": (
        "Кто должен нам на сегодня (не только за этот месяц): клиент, телефон, заказы, сумма.",
        "Бүгінгі күнге бізге кім қарыз (тек осы ай емес): клиент, телефон, тапсырыстар, сома."),
    "In Kazakhstan a business with a big turnover pays VAT: {rate}% from 1 January 2026 (it was 12% before). Our prices already include it, so the invoice writes \"including VAT\": total × {rate} / {base}. Example: an order of 116 000 ₸ includes {example} of VAT.": (
        "В Казахстане бизнес с большим оборотом платит НДС: {rate}% с 1 января 2026 года (раньше было 12%). Наши цены уже включают НДС, поэтому в счёте пишется «в т.ч. НДС»: сумма × {rate} / {base}. Пример: в заказе на 116 000 ₸ НДС составляет {example}.",
        "Қазақстанда айналымы үлкен бизнес ҚҚС төлейді: 2026 жылдың 1 қаңтарынан бастап {rate}% (бұрын 12% болған). Біздің бағаларға ҚҚС кіреді, сондықтан шотта «оның ішінде ҚҚС» деп жазылады: сома × {rate} / {base}. Мысалы: 116 000 ₸ тапсырыста ҚҚС {example}."),
    "The business pays VAT": ("Бизнес платит НДС", "Бизнес ҚҚС төлейді"),
    "The business does not pay VAT": ("Бизнес не платит НДС", "Бизнес ҚҚС төлемейді"),
    "Save": ("Сохранить", "Сақтау"),
    "Now:": ("Сейчас:", "Қазір:"),
    "pays VAT": ("платит НДС", "ҚҚС төлейді"),
    "does not pay VAT": ("не платит НДС", "ҚҚС төлемейді"),
    "Saved in the database: BUSINESSES.vat_payer.": ("Хранится в базе: BUSINESSES.vat_payer.", "Дерекқорда сақталады: BUSINESSES.vat_payer."),
    "The system looks at the sales of the last {days} days ({since} – {today}) and at how long each supplier brings the goods. A product is here when it ends before a new delivery can come (+ {buffer} days). How many: enough for the delivery time + {cover} days.": (
        "Система смотрит на продажи за последние {days} дней ({since} – {today}) и на то, за сколько дней поставщик привозит товар. Товар попадает сюда, если он закончится раньше, чем успеет прийти новая поставка (+ {buffer} дня запаса). Сколько заказать: на время доставки + {cover} дней.",
        "Жүйе соңғы {days} күндегі сатуды ({since} – {today}) және жеткізушінің тауарды неше күнде әкелетінін қарайды. Жаңа жеткізілім келгенше таусылатын тауар осында шығады (+ {buffer} күн қор). Қанша тапсырыс беру: жеткізу уақытына + {cover} күнге жетерлік."),
    "Products to buy": ("Товаров докупить", "Сатып алатын тауарлар"),
    "Orders to suppliers": ("Заказов поставщикам", "Жеткізушілерге тапсырыстар"),
    "Money needed (cost price)": ("Нужно денег (по закупке)", "Қажет ақша (сатып алу бағасымен)"),
    "brings in {n} days": ("привозит за {n} дн.", "{n} күнде әкеледі"),
    "No supplier yet": ("Поставщик не указан", "Жеткізуші көрсетілмеген"),
    "{n} days are used": ("взято {n} дней", "{n} күн алынды"),
    "Order by WhatsApp": ("Заказать в WhatsApp", "WhatsApp арқылы тапсырыс беру"),
    "Sold in {n} days": ("Продано за {n} дней", "{n} күнде сатылды"),
    "Per day": ("В день", "Күніне"),
    "Enough for": ("Хватит на", "Жетеді"),
    "Buy": ("Купить", "Сатып алу"),
    "Sum": ("Сумма", "Сома"),
    "{n} days": ("{n} дн.", "{n} күн"),
    "no cost price": ("нет закупочной цены", "сатып алу бағасы жоқ"),
    "Nothing to buy now: the stock is enough": ("Сейчас докупать ничего не нужно: запаса хватает", "Қазір ештеңе сатып алудың қажеті жоқ: қор жеткілікті"),
    "Suppliers": ("Поставщики", "Жеткізушілер"),
    "Supplier": ("Поставщик", "Жеткізуші"),
    "Days to deliver": ("Дней на доставку", "Жеткізу күндері"),
    "No suppliers yet.": ("Поставщиков пока нет.", "Әзірге жеткізушілер жоқ."),
    "Add a supplier": ("Добавить поставщика", "Жеткізуші қосу"),
    "Name": ("Название", "Атауы"),
    "Add": ("Добавить", "Қосу"),
    "Cost prices and suppliers of products": ("Закупочные цены и поставщики товаров", "Тауарлардың сатып алу бағалары мен жеткізушілері"),
    "{n} without a cost price": ("{n} без закупочной цены", "{n} сатып алу бағасыз"),
    "The cost price is what we pay the supplier: the Profit report uses it. The database checks it: more than 0, and the supplier must work with this business.": (
        "Закупочная цена — сколько мы платим поставщику; по ней считается отчёт «Прибыль». База проверяет: больше 0, и поставщик должен работать с этим бизнесом.",
        "Сатып алу бағасы — жеткізушіге қанша төлейміз; «Пайда» есебі соны пайдаланады. Дерекқор тексереді: 0-ден көп, және жеткізуші осы бизнеспен жұмыс істеуі керек."),
    "Price": ("Цена", "Баға"),
    "to": ("по", "дейін"),
    "Months from": ("Месяцы: с", "Айлар: бастап"),
    "including VAT {rate}%": ("в т.ч. НДС {rate}%", "оның ішінде ҚҚС {rate}%"),
    "including VAT": ("в т.ч. НДС", "оның ішінде ҚҚС"),
    "Company": ("Компания", "Компания"),
    "BIN / IIN": ("БИН / ИИН", "БСН / ЖСН"),
    "Payment": ("Оплата", "Төлем"),
    # Home: who to call today, WhatsApp texts (kz.py)
    "Who to call today": ("Кому позвонить сегодня", "Бүгін кімге қоңырау шалу керек"),
    "These clients order regularly, but the next order is late. One click opens WhatsApp with a ready message.": (
        "Эти клиенты заказывают регулярно, но следующий заказ запаздывает. Один клик открывает WhatsApp с готовым сообщением.",
        "Бұл клиенттер тұрақты тапсырыс береді, бірақ келесі тапсырыс кешігіп жатыр. Бір басу WhatsApp-ты дайын хабарламамен ашады."),
    "Usually orders": ("Обычно заказывает", "Әдетте тапсырыс береді"),
    "Last order": ("Последний заказ", "Соңғы тапсырыс"),
    "Message": ("Сообщение", "Хабарлама"),
    "every {n} days": ("раз в {n} дн.", "{n} күнде бір рет"),
    "orders: {n}": ("заказов: {n}", "тапсырыс: {n}"),
    "{n} days ago": ("{n} дн. назад", "{n} күн бұрын"),
    "No one is late": ("Никто не опаздывает", "Ешкім кешікпейді"),
    "Every regular client ordered on time.": ("Все постоянные клиенты заказали вовремя.", "Барлық тұрақты клиенттер уақытында тапсырыс берді."),
    "WhatsApp message in this language": ("Сообщение в WhatsApp на этом языке", "Осы тілдегі WhatsApp хабарламасы"),
    "Message the client": ("Написать клиенту", "Клиентке жазу"),
    "A ready WhatsApp message about this order, in Russian or Kazakh.": (
        "Готовое сообщение в WhatsApp об этом заказе, на русском или казахском.",
        "Осы тапсырыс туралы дайын WhatsApp хабарламасы, орыс немесе қазақ тілінде."),
    "Amount in words": ("Сумма прописью", "Сома жазбаша"),
    "Pay with Kaspi QR (demo)": ("Оплата через Kaspi QR (демо)", "Kaspi QR арқылы төлеу (демо)"),
    "Demo: a real Kaspi QR is given to the shop by Kaspi Pay after it connects. This code only shows the invoice and the sum.": (
        "Демо: настоящий Kaspi QR магазин получает в Kaspi Pay после подключения. Этот код только показывает счёт и сумму.",
        "Демо: нақты Kaspi QR-ды дүкен Kaspi Pay-ге қосылғаннан кейін алады. Бұл код тек шот пен соманы көрсетеді."),
}

# The pages of the defense (clients, tasks, warehouse, reports, ...) and the messages after actions: src/i18n_pages.py
from i18n_pages import PAGES  # noqa: E402

for _english, _translation in PAGES.items():
    WORDS.setdefault(_english, _translation)


def current():
    lang = session.get("lang")
    return lang if lang in CODES else "en"


@bp.app_template_global("tr")
def translate(text, **values):
    """The text in the language of this person; {name} parts are filled after the translation."""
    lang = current()
    if lang != "en" and text in WORDS:
        text = WORDS[text][0 if lang == "ru" else 1]
    elif lang == "en" and text.startswith("hero_"):
        text = {"hero_before": "A CRM for a ", "hero_grad": "new business", "hero_after": ""}[text]
    if "<" in text:                                   # our own texts with <strong> / <code>: shown as HTML,
        return Markup(text).format(**values)          # but a value from the database is escaped (no <script>)
    return text.format(**values) if values else text  # plain text: Jinja escapes it on the page


@bp.app_template_global("current_lang")
def current_lang():
    return current()


@bp.app_context_processor
def languages():
    return {"LANGUAGES": LANGUAGES}


@bp.before_app_request
def remember_language():
    """?lang=ru in any address: from now on this person sees the site in Russian."""
    lang = request.args.get("lang")
    if lang in CODES:
        session["lang"] = lang
