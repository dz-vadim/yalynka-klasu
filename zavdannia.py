# ЗАВДАННЯ САНТИ. Цей файл можна вільно змінювати.
#
# Кожна функція нижче - одне завдання, яке може випасти учневі.
#
#   @riven(1)                      рівень: 1, 2 або 3
#   def bud_yaka_nazva(gifts):     назва латиницею, у кожної функції своя
#       """за зростанням"""        опис, його бачить лише вчитель
#       return sorted(gifts)       правильна відповідь
#
# Додати завдання:    скопіюй будь-яку функцію, зміни назву, опис і код.
# Прибрати завдання:  видали функцію разом із рядком @riven.
# Перенести на інший рівень:  зміни число в @riven.
#
# У кожному рівні має бути хоча б одне завдання. Що їх більше, то рідше вони повторюються.
# Якщо додати в дужки n, кожен учень отримає своє таємне число від 6 до 14.
#
# gifts - список від 2 до 8 чисел, кожне від 1 до 20. Повертай список чисел.
# Після змін збережи файл і запусти ялинку знову. Програма сама перевірить завдання.
# Учні, які вже отримали завдання, збережуть його, якщо функція лишилась у файлі.
from pravyla import riven


# ==================== РІВЕНЬ 1: один рядок коду ====================

@riven(1)
def za_zrostanniam(gifts):
    """за зростанням"""
    return sorted(gifts)


@riven(1)
def za_spadanniam(gifts):
    """за спаданням"""
    return sorted(gifts, reverse=True)


@riven(1)
def zadom_napered(gifts):
    """задом наперед"""
    return gifts[::-1]


@riven(1)
def ostannii_pershym(gifts):
    """останній стає першим, решта як була"""
    return [gifts[-1]] + gifts[:-1]


@riven(1)
def pershyi_ostannim(gifts):
    """перший стає останнім, решта як була"""
    return gifts[1:] + [gifts[0]]


# ==================== РІВЕНЬ 2: два-три рядки ====================

@riven(2)
def naibilshyi_pershym(gifts):
    """найбільший стає першим, решта як була"""
    m = max(gifts)
    gifts.remove(m)
    return [m] + gifts


@riven(2)
def naimenshyi_ostannim(gifts):
    """найменший стає останнім, решта як була"""
    m = min(gifts)
    gifts.remove(m)
    return gifts + [m]


@riven(2)
def pershyi_lyshaietsia(gifts):
    """перший лишається, решта за зростанням"""
    return [gifts[0]] + sorted(gifts[1:])


@riven(2)
def obmin_krainikh(gifts):
    """перший і останній міняються місцями"""
    return [gifts[-1]] + gifts[1:-1] + [gifts[0]]


# ==================== РІВЕНЬ 3: дві групи ====================

@riven(3)
def parni_neparni(gifts):
    """парні, потім непарні, кожна група за зростанням"""
    a = [x for x in gifts if x % 2 == 0]
    b = [x for x in gifts if x % 2 != 0]
    return sorted(a) + sorted(b)


@riven(3)
def neparni_parni(gifts):
    """непарні, потім парні, кожна група за зростанням"""
    a = [x for x in gifts if x % 2 != 0]
    b = [x for x in gifts if x % 2 == 0]
    return sorted(a) + sorted(b)


@riven(3)
def bilshi_za_n(gifts, n):
    """більші за n, потім решта, кожна група за зростанням"""
    a = [x for x in gifts if x > n]
    b = [x for x in gifts if x <= n]
    return sorted(a) + sorted(b)


@riven(3)
def do_n_za_spadanniam(gifts, n):
    """до n включно, потім решта, кожна група за спаданням"""
    a = [x for x in gifts if x <= n]
    b = [x for x in gifts if x > n]
    return sorted(a, reverse=True) + sorted(b, reverse=True)
