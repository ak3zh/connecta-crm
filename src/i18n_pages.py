"""Translations of the pages shown at the defense (09.12.2026): clients, client card, tasks, warehouse, reports,
order history and repeat, businesses, invitations, password, the account archive, and the messages after actions.
English text: (Russian, Kazakh). features/i18n.py adds them to WORDS. The Kazakh texts were not checked by a native
speaker yet.
"""

PAGES = {
    # ----- common words -----
    "Search": ("Найти", "Іздеу"),
    "Show all": ("Показать всех", "Барлығын көрсету"),
    "Clear": ("Сбросить", "Тазалау"),
    "Clear all": ("Сбросить всё", "Барлығын тазалау"),
    "Cancel": ("Отмена", "Болдырмау"),
    "Delete": ("Удалить", "Жою"),
    "Archive": ("В архив", "Мұрағатқа"),
    "Restore": ("Восстановить", "Қалпына келтіру"),
    "Remove": ("Убрать", "Алып тастау"),
    "Role": ("Роль", "Рөл"),
    "Time": ("Время", "Уақыты"),
    "Due": ("Срок", "Мерзімі"),
    "Due time": ("Срок", "Мерзімі"),
    "Due date": ("Дата", "Күні"),
    "Delivery": ("Доставка", "Жеткізу"),
    "Bought": ("Купил", "Сатып алды"),
    "Average": ("Средний", "Орташа"),
    "Business": ("Бизнес", "Бизнес"),
    "People": ("Людей", "Адамдар"),
    "Employee": ("Сотрудник", "Қызметкер"),
    "Sent": ("Отправлено", "Жіберілді"),
    "yes": ("да", "иә"),
    "no": ("нет", "жоқ"),
    "now": ("сейчас", "қазір"),
    "you": ("вы", "сіз"),
    "me": ("я", "мен"),
    "everyone": ("все", "барлығы"),
    "after": ("после", "кейін"),
    "then": ("затем", "содан кейін"),
    "low": ("мало", "аз"),
    "out": ("нет", "жоқ"),
    "out of stock": ("нет в наличии", "қоймада жоқ"),
    "more": ("дороже", "қымбатырақ"),
    "less": ("дешевле", "арзанырақ"),
    "not enough": ("не хватает", "жетіспейді"),
    "confirmed": ("подтверждён", "расталды"),
    "waiting": ("ждёт", "күтуде"),
    "Admin": ("Админ", "Әкімші"),
    "Done (completed)": ("Выполнено", "Орындалды"),
    "🔒 Locked": ("🔒 Заблокирована", "🔒 Бұғатталған"),
    "Locked": ("Заблокирована", "Бұғатталған"),
    "Nothing was saved.": ("Ничего не сохранено.", "Ештеңе сақталмады."),
    "Nothing was changed.": ("Ничего не изменено.", "Ештеңе өзгертілмеді."),
    "Nothing was changed (ROLLBACK).": ("Ничего не изменено (ROLLBACK).", "Ештеңе өзгертілмеді (ROLLBACK)."),
    "Database rule failed.": ("Сработало правило базы данных.", "Дерекқор ережесі іске қосылды."),

    # ----- clients -----
    "Clients of {business}": ("Клиенты: {business}", "Клиенттер: {business}"),
    "Open a client to see everything about him and to do the next step: a new order, a follow-up task.": (
        "Откройте клиента, чтобы увидеть всё о нём и сделать следующий шаг: новый заказ или задачу.",
        "Клиент туралы бәрін көру және келесі қадамды жасау үшін оны ашыңыз: жаңа тапсырыс немесе тапсырма."),
    "Search: name, company or phone": ("Поиск: имя, компания или телефон", "Іздеу: аты, компания немесе телефон"),
    "{shown} of {total} clients": ("{shown} из {total} клиентов", "{total} клиенттің {shown}"),
    'No client matches "{q}".': ("Нет клиентов по запросу «{q}».", "«{q}» бойынша клиент табылмады."),
    "add a new client": ("добавить нового клиента", "жаңа клиент қосу"),
    "This business has no clients yet.": ("В этом бизнесе пока нет клиентов.", "Бұл бизнесте әзірге клиенттер жоқ."),
    "Full name": ("ФИО", "Аты-жөні"),
    "Company (may be empty)": ("Компания (можно не заполнять)", "Компания (бос қалдыруға болады)"),
    "BIN / IIN (12 digits, may be empty)": ("БИН / ИИН (12 цифр, можно не заполнять)",
                                            "БСН / ЖСН (12 сан, бос қалдыруға болады)"),
    "Save client": ("Сохранить клиента", "Клиентті сақтау"),
    "Possible duplicate": ("Возможный дубликат", "Мүмкін қайталану"),
    "This client may already exist:": ("Возможно, такой клиент уже есть:", "Мұндай клиент бұрыннан бар болуы мүмкін:"),
    "Save anyway": ("Всё равно сохранить", "Бәрібір сақтау"),
    "Cancel – do not save": ("Отмена – не сохранять", "Болдырмау – сақтамау"),

    # ----- client card, edit, delete -----
    "All clients": ("Все клиенты", "Барлық клиенттер"),
    "This client is deleted ({date}). Orders and tasks are kept; new orders and tasks are not allowed.": (
        "Клиент удалён ({date}). Заказы и задачи сохранены; новые заказы и задачи создавать нельзя.",
        "Клиент жойылды ({date}). Тапсырыстар мен тапсырмалар сақталды; жаңаларын жасауға болмайды."),
    "Reason": ("Причина", "Себебі"),
    "Restore client": ("Восстановить клиента", "Клиентті қалпына келтіру"),
    "New order for {name}": ("Новый заказ для {name}", "{name} үшін жаңа тапсырыс"),
    "Add a follow-up task": ("Добавить задачу", "Тапсырма қосу"),
    "Contacts": ("Контакты", "Байланыс"),
    "check digit": ("проверен", "тексерілді"),
    "not confirmed": ("не подтверждён", "расталмаған"),
    "Client since": ("Клиент с", "Клиент болған күні"),
    "Online account": ("Онлайн-кабинет", "Онлайн кабинет"),
    "Edit client": ("Изменить клиента", "Клиентті өзгерту"),
    "Delete client": ("Удалить клиента", "Клиентті жою"),
    "No tasks for this client yet.": ("У этого клиента пока нет задач.", "Бұл клиентте әзірге тапсырма жоқ."),
    "Call about the next order": ("Позвонить насчёт следующего заказа", "Келесі тапсырыс туралы қоңырау шалу"),
    "Save the task": ("Сохранить задачу", "Тапсырманы сақтау"),
    "No orders yet.": ("Заказов пока нет.", "Әзірге тапсырыс жоқ."),
    "Save changes": ("Сохранить изменения", "Өзгерістерді сақтау"),
    "This client is deleted. Restore the client first.": ("Клиент удалён. Сначала восстановите его.",
                                                          "Клиент жойылған. Алдымен оны қалпына келтіріңіз."),
    "BIN / IIN is not valid: it must be 12 digits and the last digit is a check digit. Nothing was saved.": (
        "БИН / ИИН неверный: нужно 12 цифр, последняя — контрольная. Ничего не сохранено.",
        "БСН / ЖСН қате: 12 сан болуы керек, соңғысы — бақылау саны. Ештеңе сақталмады."),
    "Client {name} saved.": ("Клиент {name} сохранён.", "{name} клиенті сақталды."),

    # ----- account archive (delete / restore) -----
    "Account archive": ("Архив аккаунтов", "Аккаунттар мұрағаты"),
    "Database check": ("Проверка БД", "Дерекқорды тексеру"),
    "Audit history": ("История в аудите", "Аудит тарихы"),
    "Delete client {name}?": ("Удалить клиента {name}?", "{name} клиентін жою керек пе?"),
    "Restore client {name}?": ("Восстановить клиента {name}?", "{name} клиентін қалпына келтіру керек пе?"),
    "Archive {name}?": ("Отправить {name} в архив?", "{name} мұрағатқа жіберу керек пе?"),
    "Restore {name}?": ("Восстановить {name}?", "{name} қалпына келтіру керек пе?"),
    "The account loses access to the CRM. Existing orders and tasks remain in the database.": (
        "Аккаунт теряет доступ к CRM. Существующие заказы и задачи остаются в базе.",
        "Аккаунт CRM-ге кіре алмайды. Бар тапсырыстар мен тапсырмалар дерекқорда қалады."),
    "The account will be active again. The account holder can sign in again.": (
        "Аккаунт снова станет активным, владелец сможет снова войти.",
        "Аккаунт қайта белсенді болады, иесі қайта кіре алады."),
    "Reason for archiving": ("Причина удаления", "Жою себебі"),
    "Account moved to the archive.": ("Аккаунт отправлен в архив.", "Аккаунт мұрағатқа жіберілді."),
    "Account restored.": ("Аккаунт восстановлен.", "Аккаунт қалпына келтірілді."),
    "This account is already in the requested state.": ("Аккаунт уже в этом состоянии.", "Аккаунт қазірдің өзінде осы күйде."),
    "Client deleted (moved to the archive). Orders and tasks are kept; you can restore the client.": (
        "Клиент удалён (перенесён в архив). Заказы и задачи сохранены; клиента можно восстановить.",
        "Клиент жойылды (мұрағатқа көшірілді). Тапсырыстар мен тапсырмалар сақталды; клиентті қалпына келтіруге болады."),
    "Client restored: the client is active again.": ("Клиент восстановлен и снова активен.",
                                                     "Клиент қалпына келтірілді және қайта белсенді."),
    "Enter a reason between 1 and {limit} characters.": ("Укажите причину: от 1 до {limit} символов.",
                                                         "Себебін жазыңыз: 1-ден {limit} таңбаға дейін."),
    "You cannot archive your own account.": ("Нельзя отправить в архив свой собственный аккаунт.",
                                             "Өз аккаунтыңызды мұрағатқа жіберуге болмайды."),

    # ----- tasks -----
    'Follow-up calls and reminders for managers. A new task starts as <strong>Open</strong>; "Complete" sets it to '
    '<strong>Done</strong>. A Done task can be <strong>reopened</strong> after a confirm window, and you choose who will '
    'follow it up. Tasks can be <strong>linked in an order</strong>: a task that waits for an unfinished task is 🔒 '
    '<strong>locked</strong> – the database does not let it be completed.': (
        "Звонки и напоминания для менеджеров. Новая задача создаётся со статусом <strong>Открыта</strong>; "
        "«Выполнить» ставит <strong>Выполнено</strong>. Выполненную задачу можно <strong>открыть заново</strong> после "
        "подтверждения и выбрать, кто ею займётся. Задачи можно <strong>связать по порядку</strong>: задача, которая ждёт "
        "невыполненную, 🔒 <strong>заблокирована</strong> — база данных не даст её выполнить.",
        "Менеджерлерге арналған қоңыраулар мен еске салғыштар. Жаңа тапсырма <strong>Ашық</strong> күйінде басталады; "
        "«Орындау» оны <strong>Орындалды</strong> етеді. Орындалған тапсырманы растаудан кейін <strong>қайта ашуға</strong> "
        "және кім айналысатынын таңдауға болады. Тапсырмаларды <strong>ретімен байланыстыруға</strong> болады: орындалмаған "
        "тапсырманы күтетін тапсырма 🔒 <strong>бұғатталған</strong> — дерекқор оны орындауға жол бермейді."),
    "New task": ("Новая задача", "Жаңа тапсырма"),
    "What to do": ("Что сделать", "Не істеу керек"),
    "Call the client about the next order": ("Позвонить клиенту насчёт следующего заказа",
                                             "Клиентке келесі тапсырыс туралы қоңырау шалу"),
    "choose client": ("выберите клиента", "клиентті таңдаңыз"),
    "choose manager": ("выберите менеджера", "менеджерді таңдаңыз"),
    "choose task": ("выберите задачу", "тапсырманы таңдаңыз"),
    "Do after task": ("Сделать после задачи", "Тапсырмадан кейін орындау"),
    "optional: the new task stays locked until this one is Done": (
        "необязательно: новая задача будет заблокирована, пока эта не выполнена",
        "міндетті емес: бұл орындалғанша жаңа тапсырма бұғатталып тұрады"),
    "no order": ("без порядка", "ретсіз"),
    "Add task": ("Добавить задачу", "Тапсырма қосу"),
    "Order of tasks": ("Порядок задач", "Тапсырмалар реті"),
    "Link two tasks that must be done one after another. Rules of the database (TRIGGERS): a task can be Done only "
    "after the tasks it waits for; no circles; a task cannot wait for itself.": (
        "Свяжите две задачи, которые нужно сделать одну за другой. Правила базы данных (TRIGGERS): задачу можно "
        "выполнить только после тех, которые она ждёт; замкнутый круг невозможен; задача не может ждать саму себя.",
        "Бірінен соң бірі орындалатын екі тапсырманы байланыстырыңыз. Дерекқор ережелері (TRIGGERS): тапсырма тек ол "
        "күтетін тапсырмалардан кейін орындалады; тұйық шеңбер болмайды; тапсырма өзін-өзі күте алмайды."),
    "can be done only after": ("можно выполнить только после", "тек мынадан кейін орындалады"),
    "Link tasks": ("Связать задачи", "Тапсырмаларды байланыстыру"),
    "All tasks": ("Все задачи", "Барлық тапсырмалар"),
    "Search: task, client or phone…": ("Поиск: задача, клиент или телефон…", "Іздеу: тапсырма, клиент немесе телефон…"),
    "Showing {shown} of {total} tasks": ("Показано {shown} из {total} задач", "{total} тапсырманың {shown} көрсетілді"),
    "Remove this link": ("Убрать эту связь", "Бұл байланысты алып тастау"),
    "Waits for an unfinished task": ("Ждёт невыполненную задачу", "Орындалмаған тапсырманы күтеді"),
    "Complete": ("Выполнить", "Орындау"),
    "Reopen task {id}? It was marked Done. The chosen manager must follow it up.": (
        "Открыть задачу {id} заново? Она отмечена как выполненная. Выбранный менеджер должен ею заняться.",
        "{id} тапсырмасын қайта ашу керек пе? Ол орындалды деп белгіленген. Таңдалған менеджер айналысуы керек."),
    "Who will follow up": ("Кто займётся", "Кім айналысады"),
    "who follows up": ("кто займётся", "кім айналысады"),
    "Reopen": ("Открыть заново", "Қайта ашу"),
    "No tasks match this filter.": ("Нет задач по этому фильтру.", "Бұл сүзгі бойынша тапсырма жоқ."),
    "Show all tasks": ("Показать все задачи", "Барлық тапсырмаларды көрсету"),
    "Due: soonest first": ("Срок: сначала ближайшие", "Мерзімі: алдымен жақындары"),
    "Due: latest first": ("Срок: сначала поздние", "Мерзімі: алдымен кештері"),
    "Client A–Z": ("Клиент А–Я", "Клиент А–Я"),
    "Manager A–Z": ("Менеджер А–Я", "Менеджер А–Я"),

    # ----- warehouse -----
    "Logged in as": ("Вы вошли как", "Сіз кірдіңіз:"),
    "Scan a barcode → the product appears → type how many arrived → stock goes up.": (
        "Отсканируйте штрихкод → появится товар → введите, сколько пришло → остаток увеличится.",
        "Штрихкодты сканерлеңіз → тауар шығады → қанша келгенін жазыңыз → қалдық көбейеді."),
    "Scan a barcode": ("Сканировать штрихкод", "Штрихкодты сканерлеу"),
    "Barcode (13 digits)": ("Штрихкод (13 цифр)", "Штрихкод (13 сан)"),
    "Barcode": ("Штрихкод", "Штрихкод"),
    "e.g.": ("например", "мысалы"),
    "Find product": ("Найти товар", "Тауарды табу"),
    "Use camera": ("Камера", "Камера"),
    "Stop camera": ("Выключить камеру", "Камераны өшіру"),
    "Hold the barcode in front of the camera…": ("Поднесите штрихкод к камере…", "Штрихкодты камераға жақындатыңыз…"),
    "This browser cannot read EAN-13 barcodes. Type the digits instead.": (
        "Этот браузер не умеет читать штрихкоды EAN-13. Введите цифры вручную.",
        "Бұл браузер EAN-13 штрихкодтарын оқи алмайды. Сандарды қолмен енгізіңіз."),
    "The camera is not available:": ("Камера недоступна:", "Камера қолжетімсіз:"),
    "Product ID": ("ID товара", "Тауар ID"),
    "Arrived now": ("Пришло сейчас", "Қазір келді"),
    "Stock after the delivery": ("Остаток после поставки", "Жеткізуден кейінгі қалдық"),
    "Add to stock": ("Добавить на склад", "Қоймаға қосу"),
    "Next scan": ("Следующий скан", "Келесі сканерлеу"),
    "A USB barcode scanner works like a keyboard: it types the 13 digits and presses Enter. No scanner? Type the "
    "digits, press <strong>Use camera</strong> (Chrome), or click <strong>Receive</strong> in the list below.": (
        "USB-сканер работает как клавиатура: вводит 13 цифр и нажимает Enter. Нет сканера? Введите цифры, нажмите "
        "<strong>Камера</strong> (Chrome) или <strong>Принять</strong> в списке ниже.",
        "USB-сканер пернетақта сияқты жұмыс істейді: 13 санды теріп, Enter басады. Сканер жоқ па? Сандарды теріңіз, "
        "<strong>Камера</strong> (Chrome) немесе төмендегі тізімде <strong>Қабылдау</strong> батырмасын басыңыз."),
    "Create a new product": ("Новый товар", "Жаңа тауар"),
    "Product name": ("Название товара", "Тауар атауы"),
    "Price (₸)": ("Цена (₸)", "Бағасы (₸)"),
    "Stock at start": ("Начальный остаток", "Бастапқы қалдық"),
    "empty = automatic shop code 200…": ("пусто = свой код магазина 200…", "бос = дүкеннің өз коды 200…"),
    "13 digits or empty": ("13 цифр или пусто", "13 сан немесе бос"),
    "Create product": ("Создать товар", "Тауар жасау"),
    "Rules in the database:": ("Правила в базе данных:", "Дерекқордағы ережелер:"),
    "Existing products": ("Товары", "Тауарлар"),
    "Search by name or barcode…": ("Поиск по названию или штрихкоду…", "Атауы немесе штрихкоды бойынша іздеу…"),
    "Showing {shown} of {total} products": ("Показано {shown} из {total} товаров", "{total} тауардың {shown} көрсетілді"),
    "Receive": ("Принять", "Қабылдау"),
    "No products found.": ("Товары не найдены.", "Тауарлар табылмады."),
    "Show all products": ("Показать все товары", "Барлық тауарларды көрсету"),
    "ID": ("ID", "ID"),
    "Name A–Z": ("Название А–Я", "Атауы А–Я"),
    "Stock: lowest first": ("Остаток: сначала меньше", "Қалдық: алдымен азы"),
    "Price: highest first": ("Цена: сначала дороже", "Бағасы: алдымен қымбаты"),
    "Low stock (< 10)": ("Мало (< 10)", "Аз (< 10)"),
    "Out of stock": ("Нет в наличии", "Қоймада жоқ"),
    "No product has this barcode yet. You can create it on the right – the barcode is already filled in.": (
        "Товара с таким штрихкодом пока нет. Его можно создать справа — штрихкод уже заполнен.",
        "Мұндай штрихкоды бар тауар әзірге жоқ. Оны оң жақта жасауға болады — штрихкод толтырылған."),
    "A barcode has only digits.": ("Штрихкод состоит только из цифр.", "Штрихкод тек сандардан тұрады."),
    "A barcode has 13 digits, this one has {n}.": ("В штрихкоде 13 цифр, а здесь {n}.", "Штрихкодта 13 сан, мұнда {n}."),
    "The last (check) digit does not match the other 12 – probably a typing mistake.": (
        "Последняя (контрольная) цифра не совпадает с остальными 12 — вероятно, опечатка.",
        "Соңғы (бақылау) сан қалған 12 санға сәйкес келмейді — қате терілген болуы мүмкін."),
    "This barcode belongs to a product of another business. Switch the business at the top.": (
        "Этот штрихкод принадлежит товару другого бизнеса. Переключите бизнес вверху.",
        "Бұл штрихкод басқа бизнестің тауарына тиесілі. Жоғарыда бизнесті ауыстырыңыз."),
    "Please log in as a warehouse employee.": ("Войдите как сотрудник склада.", "Қойма қызметкері ретінде кіріңіз."),
    "Wrong email or password, or this account is not warehouse staff.": (
        "Неверный e-mail или пароль, или это не сотрудник склада.",
        "E-mail немесе құпиясөз қате, не бұл қойма қызметкері емес."),
    "Barcode {code}: the last (check) digit does not match – probably a typing mistake. Nothing was saved.": (
        "Штрихкод {code}: последняя (контрольная) цифра не совпадает — вероятно, опечатка. Ничего не сохранено.",
        "{code} штрихкоды: соңғы (бақылау) сан сәйкес емес — қате терілген болуы мүмкін. Ештеңе сақталмады."),
    "Product {id} '{name}' created with barcode {code}.": ("Товар {id} «{name}» создан со штрихкодом {code}.",
                                                           "{id} «{name}» тауары {code} штрихкодымен жасалды."),
    "How many items arrived must be a whole number of 1 or more. Nothing was changed.": (
        "Количество пришедшего товара — целое число от 1. Ничего не изменено.",
        "Келген тауар саны 1-ден бастап бүтін сан болуы керек. Ештеңе өзгертілмеді."),
    "Delivery received: {name} {old} + {arrived} = {new} in stock": (
        "Поставка принята: {name} {old} + {arrived} = {new} на складе",
        "Жеткізу қабылданды: {name} {old} + {arrived} = қоймада {new}"),
    "Scan or type the barcode of a product first. Nothing was changed.": (
        "Сначала отсканируйте или введите штрихкод товара. Ничего не изменено.",
        "Алдымен тауардың штрихкодын сканерлеңіз немесе енгізіңіз. Ештеңе өзгертілмеді."),

    # ----- reports -----
    "Money from orders: per manager and month, top products and top clients. Cancelled orders are not sales and are "
    "left out.": (
        "Деньги по заказам: по менеджерам и месяцам, лучшие товары и клиенты. Отменённые заказы — не продажи и не учитываются.",
        "Тапсырыстардан түскен ақша: менеджерлер мен айлар бойынша, үздік тауарлар мен клиенттер. Болдырылмаған тапсырыстар "
        "сатылым емес, есептелмейді."),
    "Cancelled (not counted)": ("Отменено (не считается)", "Болдырылмады (есептелмейді)"),
    "Sales per manager per month": ("Продажи по менеджерам и месяцам", "Менеджерлер мен айлар бойынша сатылым"),
    "orders: {n}": ("заказов: {n}", "тапсырыс: {n}"),
    "All managers": ("Все менеджеры", "Барлық менеджерлер"),
    "No sales in this period": ("За этот период продаж нет", "Бұл кезеңде сатылым жоқ"),
    "Top products": ("Лучшие товары", "Үздік тауарлар"),
    "sold: {n}": ("продано: {n}", "сатылды: {n}"),
    "No products sold in this period.": ("За этот период товары не продавались.", "Бұл кезеңде тауар сатылмады."),
    "Top clients": ("Лучшие клиенты", "Үздік клиенттер"),
    "No clients bought in this period.": ("За этот период покупок не было.", "Бұл кезеңде сатып алу болмады."),

    # ----- order history and repeat -----
    "Your orders, the newest first.": ("Ваши заказы, сначала новые.", "Сіздің тапсырыстарыңыз, алдымен жаңалары."),
    "All orders, the newest first.": ("Все заказы, сначала новые.", "Барлық тапсырыстар, алдымен жаңалары."),
    "<strong>Repeat</strong> copies an order: the same products at today's prices, as a new order with status New.": (
        "<strong>Повторить</strong> копирует заказ: те же товары по сегодняшним ценам, новым заказом со статусом «Новый».",
        "<strong>Қайталау</strong> тапсырысты көшіреді: сол тауарлар бүгінгі бағамен, «Жаңа» күйіндегі жаңа тапсырыс ретінде."),
    "all clients": ("все клиенты", "барлық клиенттер"),
    "Repeat the last order": ("Повторить последний заказ", "Соңғы тапсырысты қайталау"),
    "The newest order is <strong>#{id}</strong>.": ("Последний заказ — <strong>№{id}</strong>.",
                                                     "Соңғы тапсырыс — <strong>№{id}</strong>."),
    "The newest order of this client is <strong>#{id}</strong>.": ("Последний заказ этого клиента — <strong>№{id}</strong>.",
                                                                   "Бұл клиенттің соңғы тапсырысы — <strong>№{id}</strong>."),
    "Check it and save it again in one click.": ("Проверьте его и сохраните снова в один клик.",
                                                 "Оны тексеріп, бір басумен қайта сақтаңыз."),
    "Repeat last order": ("Повторить последний", "Соңғысын қайталау"),
    "Choose a client to see the button <strong>Repeat last order</strong>.": (
        "Выберите клиента, чтобы появилась кнопка <strong>Повторить последний</strong>.",
        "<strong>Соңғысын қайталау</strong> батырмасы шығуы үшін клиентті таңдаңыз."),
    "What was in it": ("Что было в заказе", "Тапсырыста не болды"),
    "Repeat": ("Повторить", "Қайталау"),
    "There is nothing to repeat.": ("Повторять нечего.", "Қайталайтын ештеңе жоқ."),
    "Repeat order #{id}": ("Повторить заказ №{id}", "№{id} тапсырысты қайталау"),
    "old order from {date}": ("старый заказ от {date}", "{date} күнгі ескі тапсырыс"),
    "Check the lines: the new order uses <strong>today's prices</strong>. Nothing is saved until you press the button.": (
        "Проверьте строки: в новом заказе <strong>сегодняшние цены</strong>. Ничего не сохранится, пока вы не нажмёте кнопку.",
        "Жолдарды тексеріңіз: жаңа тапсырыста <strong>бүгінгі бағалар</strong>. Батырманы баспайынша ештеңе сақталмайды."),
    "Old price": ("Старая цена", "Ескі баға"),
    "Price now": ("Цена сейчас", "Қазіргі баға"),
    "In stock now": ("На складе сейчас", "Қазір қоймада"),
    "Line total now": ("Сумма строки сейчас", "Жол сомасы қазір"),
    "New total": ("Новая сумма", "Жаңа сома"),
    "was {sum}": ("было {sum}", "бұрын {sum}"),
    "New order date: <strong>{date}</strong> · delivery: <strong>{delivery}</strong> (the same number of days as "
    "before) · manager: {manager}.": (
        "Дата нового заказа: <strong>{date}</strong> · доставка: <strong>{delivery}</strong> (через столько же дней, "
        "как раньше) · менеджер: {manager}.",
        "Жаңа тапсырыс күні: <strong>{date}</strong> · жеткізу: <strong>{delivery}</strong> (бұрынғыдай күн санымен) · "
        "менеджер: {manager}."),
    "This client is archived. The database does not take new orders for him (TRIGGER) – restore the client first.": (
        "Клиент в архиве. База данных не принимает для него новые заказы (TRIGGER) — сначала восстановите клиента.",
        "Клиент мұрағатта. Дерекқор оған жаңа тапсырыс қабылдамайды (TRIGGER) — алдымен клиентті қалпына келтіріңіз."),
    "Not enough in stock now: {products}. The database will reject this order (CHECK stock_quantity >= 0) and save "
    "nothing.": (
        "Сейчас не хватает на складе: {products}. База данных отклонит заказ (CHECK stock_quantity >= 0) и ничего не сохранит.",
        "Қазір қоймада жетіспейді: {products}. Дерекқор тапсырысты қабылдамайды (CHECK stock_quantity >= 0) және ештеңе "
        "сақтамайды."),
    "Save as a new order": ("Сохранить как новый заказ", "Жаңа тапсырыс ретінде сақтау"),
    "Back to Order history": ("Назад к истории заказов", "Тапсырыстар тарихына оралу"),
    "Saved in ONE transaction (the same as New order): ORDERS + ORDER_ITEMS + stock in PRODUCTS + ORDER_STATUS_HISTORY. "
    "If one step fails, everything is undone (ROLLBACK).": (
        "Сохраняется ОДНОЙ транзакцией (как новый заказ): ORDERS + ORDER_ITEMS + остаток в PRODUCTS + "
        "ORDER_STATUS_HISTORY. Если один шаг не прошёл, всё отменяется (ROLLBACK).",
        "БІР транзакциямен сақталады (жаңа тапсырыс сияқты): ORDERS + ORDER_ITEMS + PRODUCTS қалдығы + "
        "ORDER_STATUS_HISTORY. Бір қадам өтпесе, бәрі болдырылмайды (ROLLBACK)."),
    "Order {id} repeated as new order {new}: the same products at today's prices, status New, stock updated – one "
    "transaction (COMMIT).": (
        "Заказ {id} повторён как новый заказ {new}: те же товары по сегодняшним ценам, статус «Новый», остаток обновлён — "
        "одна транзакция (COMMIT).",
        "{id} тапсырысы жаңа {new} тапсырыс ретінде қайталанды: сол тауарлар бүгінгі бағамен, «Жаңа» күйі, қалдық "
        "жаңартылды — бір транзакция (COMMIT)."),
    "Choose a client first.": ("Сначала выберите клиента.", "Алдымен клиентті таңдаңыз."),
    "This client has no orders yet – there is nothing to repeat.": ("У клиента пока нет заказов — повторять нечего.",
                                                                    "Клиентте әзірге тапсырыс жоқ — қайталайтын ештеңе жоқ."),
    "Order {id} was NOT repeated: {reason}.": ("Заказ {id} НЕ повторён: {reason}.", "{id} тапсырысы ҚАЙТАЛАНБАДЫ: {reason}."),

    # ----- businesses -----
    "One login (one e-mail or phone, one password) – several businesses. Choose the business you work in now: every "
    "list (clients, products, orders, tasks, reports) shows only that business. Your role can be different in every "
    "business.": (
        "Один вход (один e-mail или телефон, один пароль) — несколько бизнесов. Выберите бизнес, в котором работаете "
        "сейчас: все списки (клиенты, товары, заказы, задачи, отчёты) показывают только его. В каждом бизнесе роль "
        "может быть своя.",
        "Бір кіру (бір e-mail немесе телефон, бір құпиясөз) — бірнеше бизнес. Қазір жұмыс істейтін бизнесті таңдаңыз: "
        "барлық тізімдер (клиенттер, тауарлар, тапсырыстар, тапсырмалар, есептер) тек соны көрсетеді. Әр бизнесте "
        "рөліңіз әртүрлі болуы мүмкін."),
    "Businesses (demo mode)": ("Бизнесы (демо-режим)", "Бизнестер (демо режим)"),
    "My role": ("Моя роль", "Менің рөлім"),
    "Create a new business": ("Создать новый бизнес", "Жаңа бизнес ашу"),
    "For example your own shop or a second branch. You become its Admin and work in it at once. It starts empty: add "
    "the first client and products – the data of your other businesses is not there.": (
        "Например, свой магазин или второй филиал. Вы станете его Admin и сразу начнёте в нём работать. Он создаётся "
        "пустым: добавьте первого клиента и товары — данных других ваших бизнесов там нет.",
        "Мысалы, өз дүкеніңіз немесе екінші филиал. Сіз оның Admin-і боласыз және бірден жұмыс істейсіз. Ол бос "
        "басталады: алғашқы клиент пен тауарларды қосыңыз — басқа бизнестеріңіздің деректері онда жоқ."),
    "Name of the business": ("Название бизнеса", "Бизнес атауы"),
    "Create the business": ("Создать бизнес", "Бизнес ашу"),
    "Log in as an employee to create a business.": ("Чтобы создать бизнес, войдите как сотрудник.",
                                                    "Бизнес ашу үшін қызметкер ретінде кіріңіз."),
    "People in {business}": ("Люди в бизнесе {business}", "{business} бизнесіндегі адамдар"),
    "People in this business": ("Люди в этом бизнесе", "Осы бизнестегі адамдар"),
    "Login (e-mail / phone)": ("Логин (e-mail / телефон)", "Логин (e-mail / телефон)"),
    "Role here": ("Роль здесь", "Мұндағы рөлі"),
    "Remove {name} from this business? The account and the other businesses stay.": (
        "Убрать {name} из этого бизнеса? Аккаунт и другие бизнесы останутся.",
        "{name} осы бизнестен алып тастау керек пе? Аккаунт пен басқа бизнестер қалады."),
    "Add a person who already has an account": ("Добавить человека, у которого уже есть аккаунт",
                                                "Аккаунты бар адамды қосу"),
    "e-mail or phone, e.g.": ("e-mail или телефон, например", "e-mail немесе телефон, мысалы"),
    "A new person? Invite by e-mail →": ("Новый человек? Пригласите по e-mail →", "Жаңа адам ба? E-mail арқылы шақырыңыз →"),
    "The database keeps the rules (TRIGGERS): a business always keeps at least one Admin, and a person who still has "
    "clients here cannot be removed.": (
        "Правила хранит база данных (TRIGGERS): в бизнесе всегда остаётся хотя бы один Admin, а человека, у которого "
        "здесь есть клиенты, убрать нельзя.",
        "Ережелерді дерекқор сақтайды (TRIGGERS): бизнесте әрқашан кемінде бір Admin қалады, ал мұнда клиенттері бар "
        "адамды алып тастауға болмайды."),
    "You do not work in this business. Nothing was changed.": ("Вы не работаете в этом бизнесе. Ничего не изменено.",
                                                               "Сіз бұл бизнесте жұмыс істемейсіз. Ештеңе өзгертілмеді."),
    "You are working in {name} now": ("Теперь вы работаете в {name}", "Енді сіз {name} бизнесінде жұмыс істейсіз"),
    "as {role}.": ("как {role}.", "{role} ретінде."),
    "Business '{name}' created: 1 row in BUSINESSES + you are its Admin in BUSINESS_MEMBERS. You are working in it now – "
    "add the first client and products.": (
        "Бизнес «{name}» создан: 1 строка в BUSINESSES + вы его Admin в BUSINESS_MEMBERS. Вы уже работаете в нём — "
        "добавьте первого клиента и товары.",
        "«{name}» бизнесі ашылды: BUSINESSES-те 1 жол + сіз BUSINESS_MEMBERS-те оның Admin-ісіз. Сіз қазір онда жұмыс "
        "істейсіз — алғашқы клиент пен тауарларды қосыңыз."),
    "No account with '{login}'. Invite a new person on the Invite page: he gets an e-mail.": (
        "Аккаунта «{login}» нет. Пригласите нового человека на странице «Пригласить»: ему придёт письмо.",
        "«{login}» аккаунты жоқ. Жаңа адамды «Шақыру» бетінде шақырыңыз: оған хат келеді."),
    "{name} now works here as {role} (1 row in BUSINESS_MEMBERS). He uses the same login and switches at the top.": (
        "{name} теперь работает здесь как {role} (1 строка в BUSINESS_MEMBERS). Вход тот же, бизнес переключается вверху.",
        "{name} енді мұнда {role} ретінде жұмыс істейді (BUSINESS_MEMBERS-те 1 жол). Логин сол, бизнес жоғарыда ауысады."),
    "This person already works in this business.": ("Этот человек уже работает в этом бизнесе.",
                                                    "Бұл адам осы бизнесте жұмыс істеп жүр."),
    "Not added: choose a role ({e}).": ("Не добавлен: выберите роль ({e}).", "Қосылмады: рөлді таңдаңыз ({e})."),
    "Role changed to {role}.": ("Роль изменена на {role}.", "Рөл {role} болып өзгертілді."),
    "This person does not work in this business.": ("Этот человек не работает в этом бизнесе.",
                                                    "Бұл адам осы бизнесте жұмыс істемейді."),
    "The person does not work in this business any more (his account and other businesses stay).": (
        "Человек больше не работает в этом бизнесе (его аккаунт и другие бизнесы остались).",
        "Адам енді бұл бизнесте жұмыс істемейді (аккаунты мен басқа бизнестері қалды)."),

    # ----- invite, password, login -----
    "Invite an employee": ("Пригласить сотрудника", "Қызметкерді шақыру"),
    "Only the Admin. The employee gets an e-mail with a link ({hours} hours), confirms the e-mail and chooses the "
    "password himself – nobody else ever knows it.": (
        "Только Admin. Сотруднику придёт письмо со ссылкой ({hours} ч.): он подтвердит e-mail и сам придумает пароль — "
        "больше его никто не узнает.",
        "Тек Admin. Қызметкерге сілтемесі бар хат келеді ({hours} сағ.): ол e-mail-ді растап, құпиясөзді өзі ойлап "
        "табады — оны басқа ешкім білмейді."),
    "Send the invitation": ("Отправить приглашение", "Шақыру жіберу"),
    "Invitations": ("Приглашения", "Шақырулар"),
    "No invitations yet.": ("Приглашений пока нет.", "Әзірге шақыру жоқ."),
    "Invitation sent to {email} ({role}). The link works {hours} hours.": (
        "Приглашение отправлено на {email} ({role}). Ссылка действует {hours} ч.",
        "Шақыру {email} мекенжайына жіберілді ({role}). Сілтеме {hours} сағат жарамды."),
    "Change password": ("Смена пароля", "Құпиясөзді өзгерту"),
    "First the current password (so nobody at an open laptop can do it), then the new one twice. Only the new hash is "
    "saved.": (
        "Сначала текущий пароль (чтобы никто не сделал это за открытым ноутбуком), потом новый два раза. Сохраняется "
        "только хэш нового пароля.",
        "Алдымен қазіргі құпиясөз (ашық ноутбукта мұны ешкім жасамауы үшін), содан кейін жаңасы екі рет. Тек жаңа "
        "құпиясөздің хэші сақталады."),
    'An e-mail "your password was changed" goes to <strong>{email}</strong>.': (
        "Письмо «ваш пароль изменён» придёт на <strong>{email}</strong>.",
        "«Құпиясөзіңіз өзгертілді» деген хат <strong>{email}</strong> мекенжайына келеді."),
    'Forgot the current one? Log out and use "Forgot password?".': (
        "Забыли текущий? Выйдите и нажмите «Забыли пароль?».",
        "Қазіргісін ұмыттыңыз ба? Шығып, «Құпиясөзді ұмыттыңыз ба?» батырмасын басыңыз."),
    "Current password": ("Текущий пароль", "Қазіргі құпиясөз"),
    "New password (at least {n} characters)": ("Новый пароль (не меньше {n} символов)",
                                               "Жаңа құпиясөз (кемінде {n} таңба)"),
    "New password again": ("Новый пароль ещё раз", "Жаңа құпиясөз тағы бір рет"),
    "Save the new password": ("Сохранить новый пароль", "Жаңа құпиясөзді сақтау"),
    "Your password was changed: only the new hash was saved.": ("Пароль изменён: сохранён только хэш нового пароля.",
                                                                "Құпиясөз өзгертілді: тек жаңа хэш сақталды."),
    "We sent an e-mail about it to {email}.": ("Мы отправили об этом письмо на {email}.",
                                               "Бұл туралы {email} мекенжайына хат жібердік."),
    "Logged in as {name} ({role}). The password was checked against its hash.": (
        "Вы вошли как {name} ({role}). Пароль проверен по хэшу.",
        "Сіз {name} ({role}) ретінде кірдіңіз. Құпиясөз хэш бойынша тексерілді."),
    "Logged in as client {name}.": ("Вы вошли как клиент {name}.", "Сіз {name} клиенті ретінде кірдіңіз."),
    "Logged out.": ("Вы вышли.", "Сіз шықтыңыз."),

    # ----- messages after actions: orders and payments -----
    "Order {id} saved: 1 row in ORDERS, {n} row(s) in ORDER_ITEMS, stock updated in PRODUCTS, 1 row in "
    "ORDER_STATUS_HISTORY (COMMIT).": (
        "Заказ {id} сохранён: 1 строка в ORDERS, строк в ORDER_ITEMS: {n}, остаток в PRODUCTS обновлён, 1 строка в "
        "ORDER_STATUS_HISTORY (COMMIT).",
        "{id} тапсырысы сақталды: ORDERS-та 1 жол, ORDER_ITEMS-те {n} жол, PRODUCTS қалдығы жаңартылды, "
        "ORDER_STATUS_HISTORY-де 1 жол (COMMIT)."),
    "Not allowed: an order cannot go from {old} to {new}.": ("Нельзя: заказ не может перейти из «{old}» в «{new}».",
                                                             "Болмайды: тапсырыс «{old}» күйінен «{new}» күйіне өте алмайды."),
    "Order {id}: status changed from {old} to {new}": ("Заказ {id}: статус изменён с «{old}» на «{new}»",
                                                       "{id} тапсырысы: күйі «{old}» → «{new}» болып өзгертілді"),
    "; products returned to stock": ("; товары вернулись на склад", "; тауарлар қоймаға қайтарылды"),
    "; the rest is recorded as paid": ("; остаток записан как оплаченный", "; қалғаны төленді деп жазылды"),
    "Delivered on credit: the client owes the whole sum (Client debts).": (
        "Доставлено в долг: клиент должен всю сумму (страница «Долги»).",
        "Қарызға жеткізілді: клиент бүкіл соманы қарыз («Қарыздар» беті)."),
    "Write the amount as a number (for example 15000) and a date. Nothing was saved.": (
        "Укажите сумму числом (например, 15000) и дату. Ничего не сохранено.",
        "Соманы санмен (мысалы, 15000) және күнді жазыңыз. Ештеңе сақталмады."),
    "This order is already paid in full.": ("Этот заказ уже полностью оплачен.", "Бұл тапсырыс толық төленген."),
    "CHECK rule: payment method can only be Cash, Kaspi or Bank transfer. Nothing was saved.": (
        "Правило CHECK: способ оплаты — только наличные, Kaspi или перевод. Ничего не сохранено.",
        "CHECK ережесі: төлем тәсілі тек қолма-қол, Kaspi немесе аударым. Ештеңе сақталмады."),
    "Order {id}: payment {sum} ({method}) saved.": ("Заказ {id}: оплата {sum} ({method}) сохранена.",
                                                     "{id} тапсырысы: {sum} төлем ({method}) сақталды."),
    "Still owed: {sum}.": ("Ещё должен: {sum}.", "Әлі қарыз: {sum}."),
    "The order is paid in full.": ("Заказ оплачен полностью.", "Тапсырыс толық төленді."),
    "Cash": ("Наличные", "Қолма-қол"),
    "Bank transfer": ("Перевод", "Аударым"),
    "Paid button": ("Кнопка «Оплачен»", "«Төленді» батырмасы"),

    # ----- messages after actions: tasks and clients -----
    "Task order rule: {rule}. Nothing was changed.": ("Правило порядка задач: {rule}. Ничего не изменено.",
                                                      "Тапсырмалар реті ережесі: {rule}. Ештеңе өзгертілмеді."),
    "it waits for a task that is not Done yet": ("она ждёт задачу, которая ещё не выполнена",
                                                 "ол әлі орындалмаған тапсырманы күтеді"),
    "a task that waits for it is already Done – reopen that one first": (
        "задача, которая её ждёт, уже выполнена — сначала откройте заново её",
        "оны күтетін тапсырма орындалған — алдымен соны қайта ашыңыз"),
    "this link makes a circle – the tasks would wait for each other forever": (
        "эта связь замыкает круг — задачи ждали бы друг друга вечно",
        "бұл байланыс шеңбер жасайды — тапсырмалар бір-бірін мәңгі күтер еді"),
    "this task is already Done, it cannot wait for an open task": ("эта задача уже выполнена, она не может ждать открытую",
                                                                   "бұл тапсырма орындалған, ол ашық тапсырманы күте алмайды"),
    "this link already exists": ("такая связь уже есть", "мұндай байланыс бар"),
    "a task cannot wait for itself": ("задача не может ждать саму себя", "тапсырма өзін-өзі күте алмайды"),
    "this task does not exist": ("такой задачи нет", "мұндай тапсырма жоқ"),
    "Task not saved: this client belongs to another business. Switch to that business first.": (
        "Задача не сохранена: клиент из другого бизнеса. Сначала переключитесь на тот бизнес.",
        "Тапсырма сақталмады: клиент басқа бизнестен. Алдымен сол бизнеске ауысыңыз."),
    "Task {id} created: 1 row in TASKS with status Open": ("Задача {id} создана: 1 строка в TASKS со статусом «Открыта»",
                                                           "{id} тапсырмасы жасалды: TASKS-та «Ашық» күйіндегі 1 жол"),
    "1 row in TASK_DEPENDENCIES: it waits for task {after}.": ("1 строка в TASK_DEPENDENCIES: она ждёт задачу {after}.",
                                                               "TASK_DEPENDENCIES-те 1 жол: ол {after} тапсырмасын күтеді."),
    "Task not saved: {e} (a required field is empty or the client/manager/task does not exist).": (
        "Задача не сохранена: {e} (не заполнено обязательное поле или такого клиента / менеджера / задачи нет).",
        "Тапсырма сақталмады: {e} (міндетті өріс бос немесе мұндай клиент / менеджер / тапсырма жоқ)."),
    "Task {id} is locked.": ("Задача {id} заблокирована.", "{id} тапсырмасы бұғатталған."),
    "First complete task": ("Сначала выполните задачу", "Алдымен мына тапсырманы орындаңыз:"),
    "Task {id} completed": ("Задача {id} выполнена", "{id} тапсырмасы орындалды"),
    "Task {id} does not exist or is already Done.": ("Задачи {id} нет или она уже выполнена.",
                                                     "{id} тапсырмасы жоқ немесе орындалған."),
    "Choose who will follow up this task. Nothing was changed.": ("Выберите, кто займётся задачей. Ничего не изменено.",
                                                                  "Тапсырмамен кім айналысатынын таңдаңыз. Ештеңе өзгертілмеді."),
    "Task {id} reopened: status Open again, manager {user} must follow it up.": (
        "Задача {id} открыта заново: снова «Открыта», ею займётся менеджер {user}.",
        "{id} тапсырмасы қайта ашылды: қайтадан «Ашық», онымен {user} менеджер айналысады."),
    "Task {id} does not exist or is not Done.": ("Задачи {id} нет или она не выполнена.",
                                                 "{id} тапсырмасы жоқ немесе орындалмаған."),
    "Task {id} not reopened.": ("Задача {id} не открыта заново.", "{id} тапсырмасы қайта ашылмады."),
    "Choose both tasks. Nothing was changed.": ("Выберите обе задачи. Ничего не изменено.",
                                                "Екі тапсырманы да таңдаңыз. Ештеңе өзгертілмеді."),
    "Not linked: both tasks must belong to the chosen business. Nothing was changed.": (
        "Не связано: обе задачи должны быть из выбранного бизнеса. Ничего не изменено.",
        "Байланыспады: екі тапсырма да таңдалған бизнестен болуы керек. Ештеңе өзгертілмеді."),
    "Linked: task {id} can be done only after task {before}": ("Связано: задачу {id} можно выполнить только после задачи {before}",
                                                               "Байланысты: {id} тапсырмасы тек {before} тапсырмасынан кейін орындалады"),
    "Not linked.": ("Не связано.", "Байланыспады."),
    "Link removed: task {id} no longer waits for task {before}.": ("Связь убрана: задача {id} больше не ждёт задачу {before}.",
                                                                   "Байланыс алынды: {id} тапсырмасы енді {before} тапсырмасын күтпейді."),
    "This link does not exist. Nothing was changed.": ("Такой связи нет. Ничего не изменено.",
                                                       "Мұндай байланыс жоқ. Ештеңе өзгертілмеді."),
    "Client {id} '{name}' saved: 1 row in CLIENTS. What next? Create the first order or a follow-up task right on this "
    "page.": (
        "Клиент {id} «{name}» сохранён: 1 строка в CLIENTS. Что дальше? Создайте первый заказ или задачу прямо на этой странице.",
        "{id} «{name}» клиенті сақталды: CLIENTS-те 1 жол. Әрі қарай не? Осы беттен алғашқы тапсырысты немесе тапсырманы "
        "жасаңыз."),

    # ----- database rules (the message after a rejected action) -----
    "CHECK rule: not enough products in stock (stock_quantity >= 0).": (
        "Правило CHECK: на складе не хватает товара (stock_quantity >= 0).",
        "CHECK ережесі: қоймада тауар жетіспейді (stock_quantity >= 0)."),
    "CHECK rule: delivery date cannot be earlier than order date.": (
        "Правило CHECK: дата доставки не может быть раньше даты заказа.",
        "CHECK ережесі: жеткізу күні тапсырыс күнінен ерте болмайды."),
    "CHECK rule: total_amount must be greater than 0 (choose at least one product with quantity above 0).": (
        "Правило CHECK: сумма заказа должна быть больше 0 (выберите хотя бы один товар с количеством больше 0).",
        "CHECK ережесі: тапсырыс сомасы 0-ден көп болуы керек (саны 0-ден көп кемінде бір тауарды таңдаңыз)."),
    "CHECK rule: unit_price must be greater than 0.": ("Правило CHECK: цена в строке должна быть больше 0.",
                                                       "CHECK ережесі: жолдағы баға 0-ден көп болуы керек."),
    "CHECK rule: quantity must be greater than 0.": ("Правило CHECK: количество должно быть больше 0.",
                                                     "CHECK ережесі: саны 0-ден көп болуы керек."),
    "CHECK rule: price must be greater than 0.": ("Правило CHECK: цена должна быть больше 0.",
                                                  "CHECK ережесі: баға 0-ден көп болуы керек."),
    "CHECK rule: status can only be one of the allowed values.": ("Правило CHECK: статус — только из разрешённых значений.",
                                                                  "CHECK ережесі: күй тек рұқсат етілген мәндердің бірі."),
    "CHECK rule: phone must look like +7XXXXXXXXXX (+7 and 10 digits).": (
        "Правило CHECK: телефон в формате +7XXXXXXXXXX (+7 и 10 цифр).",
        "CHECK ережесі: телефон +7XXXXXXXXXX пішімінде (+7 және 10 сан)."),
    "CHECK rule: email must look like name@domain.kz.": ("Правило CHECK: e-mail в формате name@domain.kz.",
                                                         "CHECK ережесі: e-mail name@domain.kz пішімінде."),
    "UNIQUE rule: a client with this phone already exists.": ("Правило UNIQUE: клиент с таким телефоном уже есть.",
                                                              "UNIQUE ережесі: мұндай телефоны бар клиент бар."),
    "UNIQUE rule: this barcode already belongs to another product.": (
        "Правило UNIQUE: этот штрихкод уже у другого товара.",
        "UNIQUE ережесі: бұл штрихкод басқа тауарда бар."),
    "CHECK rule: a barcode must be exactly 13 digits.": ("Правило CHECK: в штрихкоде ровно 13 цифр.",
                                                         "CHECK ережесі: штрихкодта дәл 13 сан."),
    "Soft delete rule: this client is deleted. Restore the client first (DB check page).": (
        "Правило мягкого удаления: клиент удалён. Сначала восстановите его.",
        "Жұмсақ жою ережесі: клиент жойылған. Алдымен оны қалпына келтіріңіз."),
    "Task order rule (TRIGGER): the tasks must be done one after another.": (
        "Правило порядка задач (TRIGGER): задачи выполняются одна за другой.",
        "Тапсырмалар реті ережесі (TRIGGER): тапсырмалар бірінен соң бірі орындалады."),
    "Business rule (TRIGGER): this product is sold by another business.": (
        "Правило бизнесов (TRIGGER): этот товар продаёт другой бизнес.",
        "Бизнес ережесі (TRIGGER): бұл тауарды басқа бизнес сатады."),
    "Business rule (TRIGGER): this manager does not work in the business of the client.": (
        "Правило бизнесов (TRIGGER): этот менеджер не работает в бизнесе клиента.",
        "Бизнес ережесі (TRIGGER): бұл менеджер клиенттің бизнесінде жұмыс істемейді."),
    "Business rule (TRIGGER): this manager does not work in the chosen business.": (
        "Правило бизнесов (TRIGGER): этот менеджер не работает в выбранном бизнесе.",
        "Бизнес ережесі (TRIGGER): бұл менеджер таңдалған бизнесте жұмыс істемейді."),
    "Business rule (TRIGGER): this supplier works with another business.": (
        "Правило бизнесов (TRIGGER): этот поставщик работает с другим бизнесом.",
        "Бизнес ережесі (TRIGGER): бұл жеткізуші басқа бизнеспен жұмыс істейді."),
    "CHECK rule: the cost price must be more than 0.": ("Правило CHECK: закупочная цена должна быть больше 0.",
                                                        "CHECK ережесі: сатып алу бағасы 0-ден көп болуы керек."),
    "CHECK rule: days to deliver must be from 1 to 60.": ("Правило CHECK: срок поставки — от 1 до 60 дней.",
                                                          "CHECK ережесі: жеткізу мерзімі 1-ден 60 күнге дейін."),
    "Payment rule (TRIGGER): a cancelled order takes no payments.": (
        "Правило оплат (TRIGGER): отменённый заказ оплачивать нельзя.",
        "Төлем ережесі (TRIGGER): болдырылмаған тапсырысқа төлем қабылданбайды."),
    "Payment rule (TRIGGER): a payment cannot be more than the order still owes.": (
        "Правило оплат (TRIGGER): оплата не может быть больше долга по заказу.",
        "Төлем ережесі (TRIGGER): төлем тапсырыс бойынша қарыздан көп бола алмайды."),
    "CHECK rule: a payment must be more than 0.": ("Правило CHECK: оплата должна быть больше 0.",
                                                   "CHECK ережесі: төлем 0-ден көп болуы керек."),
    "CHECK rule: payment method can only be Cash, Kaspi or Bank transfer.": (
        "Правило CHECK: способ оплаты — только наличные, Kaspi или перевод.",
        "CHECK ережесі: төлем тәсілі тек қолма-қол, Kaspi немесе аударым."),
    "CHECK rule: BIN / IIN must be 12 digits with a correct check digit.": (
        "Правило CHECK: в БИН / ИИН 12 цифр и верная контрольная цифра.",
        "CHECK ережесі: БСН / ЖСН-да 12 сан және дұрыс бақылау саны."),
    "NOT NULL rule: name, phone and manager are required.": ("Правило NOT NULL: имя, телефон и менеджер обязательны.",
                                                             "NOT NULL ережесі: аты, телефоны және менеджері міндетті."),
    "FOREIGN KEY rule: the linked row does not exist (no orphan records).": (
        "Правило FOREIGN KEY: связанной строки нет (записей-сирот не бывает).",
        "FOREIGN KEY ережесі: байланысты жол жоқ (жетім жазбалар болмайды)."),
    "PRIMARY KEY / UNIQUE rule: this value already exists.": ("Правило PRIMARY KEY / UNIQUE: такое значение уже есть.",
                                                              "PRIMARY KEY / UNIQUE ережесі: мұндай мән бар."),

    # ----- search everywhere (features/search.py) -----
    "Search…": ("Поиск…", "Іздеу…"),
    "Search everywhere": ("Поиск по всему", "Барлығы бойынша іздеу"),
    "One search over the business chosen at the top:": ("Один поиск по бизнесу, выбранному вверху:",
                                                        "Жоғарыда таңдалған бизнес бойынша бір іздеу:"),
    "Name, phone, order number, task or barcode": ("Имя, телефон, номер заказа, задача или штрихкод",
                                                   "Аты, телефоны, тапсырыс нөмірі, тапсырма немесе штрихкод"),
    'Found for "{q}": {n}': ("Найдено по «{q}»: {n}", "«{q}» бойынша табылды: {n}"),
    "Examples:": ("Примеры:", "Мысалдар:"),
    "Nothing found.": ("Ничего не найдено.", "Ештеңе табылмады."),
    "Stock": ("Остаток", "Қалдық"),
    "Show all {n} →": ("Показать все {n} →", "Барлық {n} көрсету →"),
    # ----- calmer client tables (Home "Who to call today", Debts) -----
    "usually every {n} days": ("обычно раз в {n} дн.", "әдетте {n} күнде бір рет"),
    # ----- analytics with charts (features/dashboard.py) -----
    "Analytics": ("Аналитика", "Талдау"),
    "Sales, clients, products and payments of this business for {first} – {last}. Cancelled orders are not counted.": (
        "Продажи, клиенты, товары и оплаты этого бизнеса за {first} – {last}. Отменённые заказы не считаются.",
        "Осы бизнестің {first} – {last} аралығындағы сатылымы, клиенттері, тауарлары және төлемдері. Болдырылмаған "
        "тапсырыстар есептелмейді."),
    "Period": ("Период", "Кезең"),
    "{n} months": ("{n} мес.", "{n} ай"),
    "Average check": ("Средний чек", "Орташа чек"),
    "New clients": ("Новые клиенты", "Жаңа клиенттер"),
    "new clients": ("новых клиентов", "жаңа клиент"),
    "vs the {n} months before": ("к прошлым {n} мес.", "алдыңғы {n} аймен салыстырғанда"),
    "nothing to compare with": ("не с чем сравнить", "салыстыратын ештеңе жоқ"),
    "Revenue by month": ("Выручка по месяцам", "Айлар бойынша түсім"),
    "Show as a table": ("Показать таблицей", "Кесте түрінде көрсету"),
    "New clients by month": ("Новые клиенты по месяцам", "Айлар бойынша жаңа клиенттер"),
    "Orders by day of the week": ("Заказы по дням недели", "Апта күндері бойынша тапсырыстар"),
    "orders": ("заказов", "тапсырыс"),
    "Top 5 products by revenue": ("Топ-5 товаров по выручке", "Түсім бойынша үздік 5 тауар"),
    "How clients pay": ("Как платят клиенты", "Клиенттер қалай төлейді"),
    "Payments received in this period, by method.": ("Оплаты за этот период по способам.",
                                                     "Осы кезеңдегі төлемдер, тәсілдері бойынша."),
    "New and returning buyers": ("Новые и постоянные покупатели", "Жаңа және тұрақты сатып алушылар"),
    "{n} clients bought in this period.": ("За этот период покупали клиентов: {n}.", "Осы кезеңде сатып алған клиенттер: {n}."),
    "First order in this period": ("Первый заказ в этом периоде", "Алғашқы тапсырыс осы кезеңде"),
    "Bought before too": ("Покупали и раньше", "Бұрын да сатып алған"),
    "No data in this period.": ("За этот период данных нет.", "Бұл кезеңде деректер жоқ."),
    "K": ("тыс.", "мың"),
    "M": ("млн", "млн"),
    "All charts →": ("Все графики →", "Барлық графиктер →"),
    "Method not given (the Paid button)": ("Способ не указан (кнопка «Оплачен»)", "Тәсілі көрсетілмеген («Төленді» батырмасы)"),
    "Chart type": ("Вид графика", "График түрі"),
    "Line": ("Линия", "Сызық"),
    "Columns": ("Столбцы", "Бағандар"),
    "Bars": ("Полосы", "Жолақтар"),
    "Bar": ("Полоса", "Жолақ"),
    "Pie": ("Круговая", "Дөңгелек"),
    "clients: {n}": ("клиентов: {n}", "клиенттер: {n}"),
    # Discount simulator on the order card (templates/order.html, static/deal_sim.js)
    "Discount simulator": ("Симулятор скидки", "Жеңілдік симуляторы"),
    "Only a preview: the order and its total do not change.": ("Только предварительный расчёт: заказ и его сумма не меняются.", "Тек алдын ала есеп: тапсырыс пен оның сомасы өзгермейді."),
    "Price before the discount, ₸": ("Исходная цена, ₸", "Жеңілдікке дейінгі баға, ₸"),
    "From the order total.": ("Из суммы заказа.", "Тапсырыс сомасынан."),
    "Cost, ₸": ("Себестоимость, ₸", "Өзіндік құны, ₸"),
    "Type it by hand": ("Введите вручную", "Қолмен енгізіңіз"),
    "From the products: quantity × cost price.": ("Из товаров: количество × себестоимость.", "Тауарлардан: саны × өзіндік құны."),
    "Products without a cost price in the order: {n}. Type the cost by hand.": ("У товаров заказа без себестоимости: {n}. Введите себестоимость вручную.", "Тапсырыстағы өзіндік құны жоқ тауарлар: {n}. Өзіндік құнын қолмен енгізіңіз."),
    "No cost price in the products: type the cost by hand.": ("У товаров нет себестоимости: введите её вручную.", "Тауарларда өзіндік құны жоқ: оны қолмен енгізіңіз."),
    "Minimum profit, ₸": ("Минимальная прибыль, ₸", "Ең аз пайда, ₸"),
    "Remembered in this browser.": ("Запоминается в этом браузере.", "Осы браузерде сақталады."),
    "Discount, %": ("Скидка, %", "Жеңілдік, %"),
    "Set the maximum": ("Поставить максимальную", "Ең үлкенін қою"),
    "Final price": ("Итоговая цена", "Қорытынды баға"),
    "Maximum allowed discount": ("Максимальная допустимая скидка", "Рұқсат етілген ең үлкен жеңілдік"),
    "Type a price above 0.": ("Введите цену больше 0.", "0-ден жоғары бағаны енгізіңіз."),
    "Type the cost: 0 or more.": ("Введите себестоимость: 0 или больше.", "Өзіндік құнын енгізіңіз: 0 немесе көп."),
    "Type the minimum profit: 0 or more.": ("Введите минимальную прибыль: 0 или больше.", "Ең аз пайданы енгізіңіз: 0 немесе көп."),
    "A discount from 0 to 100%.": ("Скидка — от 0 до 100%.", "Жеңілдік — 0-ден 100%-ға дейін."),
    "Fix the fields marked in red.": ("Исправьте поля, отмеченные красным.", "Қызылмен белгіленген өрістерді түзетіңіз."),
    "Even with no discount the profit is below the minimum.": ("Даже без скидки прибыль ниже минимальной.", "Жеңілдіксіз де пайда ең аз мөлшерден төмен."),
    "{sum} short of the minimum profit.": ("До минимальной прибыли не хватает {sum}.", "Ең аз пайдаға {sum} жетпейді."),
    "The profit is not below the minimum.": ("Прибыль не ниже минимальной.", "Пайда ең аз мөлшерден төмен емес."),
}
