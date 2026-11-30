"""Eğitim verisi için hata şablonları.

Her şablon bir hata türünün iki halini içerir:
- buggy: hatalı kod. Raporlanacak satırın sonunda "# <BUG>" işareti var (veri üretilirken silinir).
- clean: aynı işin doğru yapılmış hali. Model bunu da görür ve burada bulgu yazmamayı öğrenir.

Kod içindeki $isim yer tutucuları her örnekte rastgele adlarla doldurulur (string.Template).
Böylece model belirli bir değişken adını değil, hatanın kalıbını öğrenir.
"""

from dataclasses import dataclass, field

BUG_MARK = "# <BUG>"


@dataclass
class BugTemplate:
    key: str
    category: str  # bug_risk | security | performance | readability
    severity: str  # high | medium | low
    title: str
    explanation: str
    suggestion: str
    buggy: str
    clean: str
    imports: tuple[str, ...] = ()
    slots: dict[str, list[str]] = field(default_factory=dict)  # şablona özel yer tutucular


T = BugTemplate

TEMPLATES: list[BugTemplate] = [
    # ------------------------------------------------------------------ security
    T(
        "sql_fstring", "security", "high",
        "SQL injection",
        "Kullanıcıdan gelen $arg değeri f-string ile doğrudan SQL sorgusuna ekleniyor; saldırgan sorguyu değiştirebilir.",
        "Parametreli sorgu kullanın: cursor.execute(\"... WHERE $col = ?\", ($arg,))",
        buggy='''def $fn(conn, $arg):
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM $table WHERE $col = '{$arg}'")  # <BUG>
    return cursor.fetchall()
''',
        clean='''def $fn(conn, $arg):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM $table WHERE $col = ?", ($arg,))
    return cursor.fetchall()
''',
    ),
    T(
        "sql_concat", "security", "high",
        "SQL injection (string birleştirme)",
        "Sorgu, $arg değeri string birleştirmeyle eklenerek oluşturuluyor; bu SQL injection açığına yol açar.",
        "Değeri sorguya eklemek yerine parametre olarak geçin.",
        buggy='''def $fn(db, $arg):
    query = "DELETE FROM $table WHERE $col = '" + $arg + "'"  # <BUG>
    db.execute(query)
    db.commit()
''',
        clean='''def $fn(db, $arg):
    db.execute("DELETE FROM $table WHERE $col = ?", ($arg,))
    db.commit()
''',
    ),
    T(
        "shell_true", "security", "high",
        "Komut enjeksiyonu (shell=True)",
        "$arg değeri shell=True ile kabuğa aktarılıyor; içine '; rm -rf' gibi ek komutlar yazılabilir.",
        "shell=True kullanmayın, argümanları liste olarak verin: subprocess.run([\"$cmd\", $arg], check=True)",
        imports=("import subprocess",),
        buggy='''def $fn($arg):
    result = subprocess.run(f"$cmd {$arg}", shell=True, capture_output=True)  # <BUG>
    return result.returncode == 0
''',
        clean='''def $fn($arg):
    result = subprocess.run(["$cmd", $arg], capture_output=True, check=False)
    return result.returncode == 0
''',
    ),
    T(
        "os_system", "security", "high",
        "Komut enjeksiyonu (os.system)",
        "os.system'e $arg değeri birleştirilerek veriliyor; kullanıcı girdisi kabuk komutu olarak çalışabilir.",
        "subprocess.run ile argüman listesi kullanın.",
        imports=("import os", "import subprocess"),
        buggy='''def $fn($arg):
    os.system("$cmd " + $arg)  # <BUG>
''',
        clean='''def $fn($arg):
    subprocess.run(["$cmd", $arg], check=True)
''',
    ),
    T(
        "pickle_loads", "security", "high",
        "Güvensiz deserialization (pickle)",
        "pickle.loads güvenilmeyen veriyle kullanıldığında uzaktan kod çalıştırmaya (RCE) izin verir.",
        "Dışarıdan gelen veri için json gibi güvenli bir format kullanın.",
        imports=("import pickle", "import json"),
        buggy='''def $fn($arg):
    return pickle.loads($arg)  # <BUG>
''',
        clean='''def $fn($arg):
    return json.loads($arg)
''',
    ),
    T(
        "eval_input", "security", "high",
        "eval ile kod çalıştırma",
        "eval, $arg içindeki herhangi bir Python kodunu çalıştırır; girdi kullanıcıdan geliyorsa ciddi bir açıktır.",
        "Sadece veri okunacaksa ast.literal_eval kullanın.",
        imports=("import ast",),
        buggy='''def $fn($arg):
    value = eval($arg)  # <BUG>
    return value
''',
        clean='''def $fn($arg):
    value = ast.literal_eval($arg)
    return value
''',
    ),
    T(
        "hardcoded_secret", "security", "high",
        "Kod içine yazılmış gizli anahtar",
        "$secretname değeri kaynak koda düz metin olarak yazılmış; repoya erişen herkes bu anahtarı görebilir.",
        "Gizli değerleri ortam değişkeninden okuyun: os.environ[\"$secretenv\"]",
        imports=("import os",),
        buggy='''def $fn():
    $secretname = "$secretvalue"  # <BUG>
    return {"Authorization": f"Bearer {$secretname}"}
''',
        clean='''def $fn():
    $secretname = os.environ["$secretenv"]
    return {"Authorization": f"Bearer {$secretname}"}
''',
    ),
    T(
        "yaml_load", "security", "high",
        "Güvensiz YAML yükleme",
        "yaml.load güvenli bir Loader verilmeden kullanıldığında dosyadaki nesneler çalıştırılabilir.",
        "yaml.safe_load kullanın.",
        imports=("import yaml",),
        buggy='''def $fn($path):
    with open($path) as f:
        return yaml.load(f, Loader=yaml.Loader)  # <BUG>
''',
        clean='''def $fn($path):
    with open($path) as f:
        return yaml.safe_load(f)
''',
    ),
    T(
        "verify_false", "security", "medium",
        "TLS sertifika doğrulaması kapalı",
        "verify=False ile sertifika doğrulanmıyor; araya giren biri trafiği okuyup değiştirebilir.",
        "verify=False'u kaldırın; gerekiyorsa doğru CA dosyasını verin.",
        imports=("import requests",),
        buggy='''def $fn(url):
    response = requests.get(url, timeout=10, verify=False)  # <BUG>
    response.raise_for_status()
    return response.json()
''',
        clean='''def $fn(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()
''',
    ),
    T(
        "md5_password", "security", "high",
        "Parola için zayıf hash (MD5)",
        "Parolalar MD5 ile hash'leniyor; MD5 hızlı ve tuzsuz olduğu için kolayca kırılır.",
        "bcrypt veya hashlib.pbkdf2_hmac gibi tuzlu ve yavaş bir yöntem kullanın.",
        imports=("import hashlib", "import os"),
        buggy='''def $fn(password):
    return hashlib.md5(password.encode()).hexdigest()  # <BUG>
''',
        clean='''def $fn(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + ":" + digest.hex()
''',
    ),
    # ------------------------------------------------------------------ bug_risk
    T(
        "unbound_local", "bug_risk", "high",
        "Tanımsız kalabilen değişken (UnboundLocalError)",
        "Hiçbir koşul sağlanmazsa $var değişkeni tanımlanmaz ve bu satırda UnboundLocalError oluşur.",
        "Koşullardan önce $var için varsayılan bir değer atayın veya else bloğu ekleyin.",
        buggy='''def $fn(price, $arg):
    if $arg["$flag1"]:
        $var = 0.2
    elif $arg["$flag2"]:
        $var = 0.1
    return price * (1 - $var)  # <BUG>
''',
        clean='''def $fn(price, $arg):
    $var = 0.0
    if $arg["$flag1"]:
        $var = 0.2
    elif $arg["$flag2"]:
        $var = 0.1
    return price * (1 - $var)
''',
    ),
    T(
        "zero_division", "bug_risk", "medium",
        "Boş listede sıfıra bölme",
        "$items boş olduğunda len($items) sıfır olur ve ZeroDivisionError fırlatılır.",
        "Bölmeden önce listenin boş olup olmadığını kontrol edin.",
        buggy='''def $fn($items):
    total = sum($items)
    return total / len($items)  # <BUG>
''',
        clean='''def $fn($items):
    if not $items:
        return 0.0
    return sum($items) / len($items)
''',
    ),
    T(
        "mutable_default", "bug_risk", "medium",
        "Değiştirilebilir varsayılan argüman",
        "Varsayılan liste tüm çağrılar arasında paylaşılır; bir çağrıda eklenen eleman sonraki çağrılarda da görünür.",
        "Varsayılanı None yapın ve fonksiyon içinde yeni liste oluşturun.",
        buggy='''def $fn($arg, $acc=[]):  # <BUG>
    $acc.append($arg)
    return $acc
''',
        clean='''def $fn($arg, $acc=None):
    if $acc is None:
        $acc = []
    $acc.append($arg)
    return $acc
''',
    ),
    T(
        "swallowed_exception", "bug_risk", "medium",
        "Hata sessizce yutuluyor",
        "except bloğu hiçbir şey yapmadan geçiyor; hata oluştuğunda fonksiyon sessizce None döndürür ve sorun gizlenir.",
        "Hatayı loglayın ve ya yeniden fırlatın ya da anlamlı bir değer döndürün.",
        imports=("import json", "import logging"),
        buggy='''def $fn($path):
    try:
        with open($path) as f:
            return json.load(f)
    except Exception:  # <BUG>
        pass
''',
        clean='''def $fn($path):
    try:
        with open($path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        logging.exception("Dosya okunamadı: %s", $path)
        raise
''',
    ),
    T(
        "off_by_one", "bug_risk", "high",
        "Dizi sınırı aşılıyor (IndexError)",
        "Döngü len($items) + 1 kez dönüyor; son adımda $items[i] listenin dışına çıkar ve IndexError oluşur.",
        "range(len($items)) kullanın ya da doğrudan elemanlar üzerinde dönün.",
        buggy='''def $fn($items):
    total = 0
    for i in range(len($items) + 1):  # <BUG>
        total += $items[i]
    return total
''',
        clean='''def $fn($items):
    total = 0
    for value in $items:
        total += value
    return total
''',
    ),
    T(
        "none_unchecked", "bug_risk", "medium",
        "None kontrolü eksik",
        "dict.get anahtar yoksa None döndürür; bu satırda None üzerinde indeksleme yapılırsa TypeError oluşur.",
        "Değerin None olup olmadığını kontrol edin.",
        buggy='''def $fn($store, $arg):
    $var = $store.get($arg)
    return $var["$col"]  # <BUG>
''',
        clean='''def $fn($store, $arg):
    $var = $store.get($arg)
    if $var is None:
        return None
    return $var["$col"]
''',
    ),
    # ------------------------------------------------------------------ performance
    T(
        "file_not_closed", "performance", "medium",
        "Dosya kapatılmıyor (kaynak sızıntısı)",
        "Dosya açılıyor ama kapatılmıyor; çok sayıda çağrıda açık dosya tanıtıcıları tükenebilir.",
        "with open(...) as f: kullanın.",
        buggy='''def $fn($path):
    f = open($path)  # <BUG>
    data = f.read()
    return data.splitlines()
''',
        clean='''def $fn($path):
    with open($path) as f:
        data = f.read()
    return data.splitlines()
''',
    ),
    T(
        "nested_duplicates", "performance", "medium",
        "Gereksiz iç içe döngü (O(n^2) ve üstü)",
        "İç içe iki döngü ve liste içinde 'not in' araması karmaşıklığı O(n^3)'e çıkarıyor; büyük listelerde çok yavaşlar.",
        "Görülen elemanları bir set'te tutarak tek geçişte bulun.",
        buggy='''def $fn($items):
    result = []
    for i in range(len($items)):  # <BUG>
        for j in range(len($items)):
            if i != j and $items[i] == $items[j] and $items[i] not in result:
                result.append($items[i])
    return result
''',
        clean='''def $fn($items):
    seen, result = set(), set()
    for value in $items:
        if value in seen:
            result.add(value)
        seen.add(value)
    return list(result)
''',
    ),
    T(
        "string_concat_loop", "performance", "low",
        "Döngüde string birleştirme",
        "Her adımda yeni bir string oluşturuluyor; uzun listelerde karesel maliyete yol açar.",
        "Parçaları listede toplayıp sonunda ', '.join(...) kullanın.",
        buggy='''def $fn($items):
    text = ""
    for value in $items:
        text += str(value) + ", "  # <BUG>
    return text.rstrip(", ")
''',
        clean='''def $fn($items):
    return ", ".join(str(value) for value in $items)
''',
    ),
    T(
        "regex_in_loop", "performance", "low",
        "Döngü içinde regex derleme",
        "re.compile her satırda yeniden çağrılıyor; desen döngüden önce bir kez derlenmeli.",
        "Deseni döngünün dışında derleyin.",
        imports=("import re",),
        buggy='''def $fn(lines):
    matches = []
    for line in lines:
        pattern = re.compile(r"$regex")  # <BUG>
        if pattern.search(line):
            matches.append(line)
    return matches
''',
        clean='''def $fn(lines):
    pattern = re.compile(r"$regex")
    return [line for line in lines if pattern.search(line)]
''',
    ),
    T(
        "query_in_loop", "performance", "medium",
        "Döngü içinde veritabanı sorgusu (N+1)",
        "Her id için ayrı bir sorgu çalıştırılıyor; kayıt sayısı arttıkça veritabanına yüzlerce istek gider.",
        "Tek sorguda WHERE id IN (...) ile hepsini çekin.",
        buggy='''def $fn(cursor, ids):
    rows = []
    for item_id in ids:
        cursor.execute("SELECT * FROM $table WHERE id = ?", (item_id,))  # <BUG>
        rows.append(cursor.fetchone())
    return rows
''',
        clean='''def $fn(cursor, ids):
    placeholders = ", ".join("?" for _ in ids)
    cursor.execute(f"SELECT * FROM $table WHERE id IN ({placeholders})", tuple(ids))
    return cursor.fetchall()
''',
    ),
    # ------------------------------------------------------------------ readability
    T(
        "eq_true", "readability", "low",
        "Gereksiz True karşılaştırması",
        "Bir değeri '== True' ile karşılaştırmak gereksizdir ve okunabilirliği düşürür.",
        "Doğrudan 'if $var:' yazın.",
        buggy='''def $fn($var):
    if $var == True:  # <BUG>
        return "$label"
    return "-"
''',
        clean='''def $fn($var):
    if $var:
        return "$label"
    return "-"
''',
    ),
    T(
        "eq_none", "readability", "low",
        "None ile == karşılaştırması",
        "None ile karşılaştırma '==' yerine 'is' ile yapılmalı; '==' özel __eq__ tanımlarında yanlış sonuç verebilir.",
        "'if $var is None:' kullanın.",
        buggy='''def $fn($var):
    if $var == None:  # <BUG>
        return []
    return list($var)
''',
        clean='''def $fn($var):
    if $var is None:
        return []
    return list($var)
''',
    ),
]


# =============================================================================
# v2 (2026-11-28)
# v1 modeli test setinde şablona birebir benzemeyen kodu kaçırdı (aşırı uyum): md5'i bulup sha1'i,
# değişkendeki parolayı bulup sözlükteki parolayı kaçırdı; eğitimde görmediği türlerde recall %13 kaldı.
# Çözüm: (1) mevcut türlere farklı yazımlar, (2) yeni hata türleri.
# Test setindeki "eğitimde görülmeyen" (ood) türler BİLEREK eklenmedi: path traversal, yetki kontrolü,
# hassas veri loglama, timeout, JWT doğrulama, random ile token, listeyi döngüde değiştirme, lambda geç
# bağlama, kullanılmayan dönüş değeri, `is` ile sabit karşılaştırma, tam sayı bölmesi, assert ile doğrulama,
# para yuvarlama, listede üyelik araması. Böylece v2'nin genelleme ölçümü geçerli kalır.
# =============================================================================
TEMPLATES += [
    # ------------------------------------------------------------------ mevcut türlerin farklı yazımları
    T(
        "sql_percent", "security", "high",
        "SQL injection (% ile biçimlendirme)",
        "Sorgu metni % operatörüyle $arg eklenerek oluşturuluyor; sürücünün parametre mekanizması devre dışı kalır ve SQL injection mümkün olur.",
        "Değeri ayrı parametre olarak verin: cursor.execute(\"... WHERE $col = %s\", ($arg,))",
        buggy='''def $fn(cursor, $arg):
    cursor.execute("SELECT id, $col FROM $table WHERE $col = '%s'" % $arg)  # <BUG>
    return cursor.fetchone()
''',
        clean='''def $fn(cursor, $arg):
    cursor.execute("SELECT id, $col FROM $table WHERE $col = %s", ($arg,))
    return cursor.fetchone()
''',
    ),
    T(
        "sql_format", "security", "high",
        "SQL injection (str.format)",
        "$arg değeri str.format ile sorgu metnine yerleştiriliyor; kullanıcı girdisi sorgunun bir parçası haline gelir.",
        "Parametreli sorgu kullanın; değeri sorgu metnine hiç eklemeyin.",
        buggy='''def $fn(session, $arg, status):
    sql = "UPDATE $table SET status = '{}' WHERE $col = '{}'".format(status, $arg)  # <BUG>
    session.execute(sql)
    session.commit()
''',
        clean='''def $fn(session, $arg, status):
    sql = text("UPDATE $table SET status = :status WHERE $col = :value")
    session.execute(sql, {"status": status, "value": $arg})
    session.commit()
''',
    ),
    T(
        "shell_popen", "security", "high",
        "Komut enjeksiyonu (Popen, shell=True)",
        "Komut, $arg eklenerek tek bir string halinde shell=True ile çalıştırılıyor; girdideki ; veya && ile başka komutlar çalıştırılabilir.",
        "Argümanları liste olarak verin ve shell=True kullanmayın.",
        imports=("import subprocess",),
        buggy='''def $fn($arg):
    proc = subprocess.Popen("$cmd " + $arg, shell=True, stdout=subprocess.PIPE)  # <BUG>
    output, _ = proc.communicate()
    return output.decode()
''',
        clean='''def $fn($arg):
    proc = subprocess.Popen(["$cmd", $arg], stdout=subprocess.PIPE)
    output, _ = proc.communicate()
    return output.decode()
''',
    ),
    T(
        "hardcoded_secret_kwarg", "security", "high",
        "Kod içine yazılmış gizli anahtar",
        "İstemci, kaynak koda düz metin yazılmış bir $secretname ile oluşturuluyor; repoya erişen herkes bu değeri görebilir.",
        "Anahtarı ortam değişkeninden veya bir gizli bilgi yöneticisinden okuyun: os.environ[\"$secretenv\"]",
        imports=("import os",),
        buggy='''def $fn(base_url):
    return $client(
        base_url=base_url,
        $secretname="$secretvalue",  # <BUG>
        timeout=10,
    )
''',
        clean='''def $fn(base_url):
    return $client(
        base_url=base_url,
        $secretname=os.environ["$secretenv"],
        timeout=10,
    )
''',
        slots={"client": ["PaymentClient", "StorageClient", "MailClient", "ApiClient", "SmsGateway"]},
    ),
    T(
        "hardcoded_secret_dict", "security", "high",
        "Ayarlarda düz metin gizli bilgi",
        "Ayar sözlüğünde $secretname değeri açıkça yazılmış; kod paylaşıldığında veya repoya gönderildiğinde gizli bilgi sızar.",
        "Değeri ortam değişkeninden okuyun: os.environ[\"$secretenv\"]",
        imports=("import os",),
        buggy='''def $fn():
    return {
        "host": os.getenv("SERVICE_HOST", "localhost"),
        "user": "service",
        "$secretname": "$secretvalue",  # <BUG>
    }
''',
        clean='''def $fn():
    return {
        "host": os.getenv("SERVICE_HOST", "localhost"),
        "user": "service",
        "$secretname": os.environ["$secretenv"],
    }
''',
    ),
    T(
        "fast_hash_password", "security", "high",
        "Parola için hızlı hash ($weakhash)",
        "Parola $weakhash ile hash'leniyor; bu algoritma parola saklamak için fazla hızlıdır ve kaba kuvvetle kolayca kırılır.",
        "Parolalar için bcrypt, argon2 veya hashlib.pbkdf2_hmac gibi yavaş ve tuzlu bir yöntem kullanın.",
        imports=("import hashlib", "import os"),
        buggy='''def $fn(user, password):
    user.password_hash = hashlib.$weakhash(password.encode("utf-8")).hexdigest()  # <BUG>
    user.save()
''',
        clean='''def $fn(user, password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    user.password_hash = salt.hex() + ":" + digest.hex()
    user.save()
''',
        slots={"weakhash": ["sha1", "sha256", "sha512", "md5"]},
    ),
    T(
        "pickle_load_file", "security", "high",
        "Güvensiz deserialization (pickle.load)",
        "Kullanıcının yüklediği dosya pickle ile açılıyor; hazırlanmış bir dosya sunucuda kod çalıştırabilir.",
        "Dış kaynaklı dosyalar için JSON gibi güvenli bir format kullanın.",
        imports=("import json", "import pickle"),
        buggy='''def $fn(upload):
    with upload.open("rb") as f:
        $var = pickle.load(f)  # <BUG>
    return $var
''',
        clean='''def $fn(upload):
    with upload.open("rb") as f:
        $var = json.load(f)
    return $var
''',
    ),
    T(
        "yaml_unsafe", "security", "high",
        "Güvensiz YAML yükleme",
        "$yamlcall YAML içindeki etiketlerden Python nesneleri oluşturabilir; kötü niyetli bir içerik kod çalıştırabilir.",
        "yaml.safe_load kullanın.",
        imports=("import yaml",),
        buggy='''def $fn(text):
    data = $yamlcall  # <BUG>
    return data or {}
''',
        clean='''def $fn(text):
    data = yaml.safe_load(text)
    return data or {}
''',
        slots={"yamlcall": ["yaml.unsafe_load(text)", "yaml.load(text, Loader=yaml.UnsafeLoader)"]},
    ),
    T(
        "mutable_default_init", "bug_risk", "medium",
        "Değiştirilebilir varsayılan argüman (__init__)",
        "$acc için varsayılan liste tüm nesneler arasında paylaşılır; bir nesneye eklenen eleman diğer nesnelerde de görünür.",
        "Varsayılanı None yapın ve __init__ içinde yeni bir liste oluşturun.",
        buggy='''class $cls:
    def __init__(self, name, $acc=[]):  # <BUG>
        self.name = name
        self.$acc = $acc

    def add(self, value):
        self.$acc.append(value)
''',
        clean='''class $cls:
    def __init__(self, name, $acc=None):
        self.name = name
        self.$acc = list($acc) if $acc is not None else []

    def add(self, value):
        self.$acc.append(value)
''',
        slots={"cls": ["Cart", "Exporter", "Scheduler", "Playlist", "Batch", "Pipeline", "Inbox"]},
    ),
    T(
        "swallowed_bare_except", "bug_risk", "medium",
        "Çıplak except ile hata yutuluyor",
        "Çıplak except her hatayı (KeyboardInterrupt dahil) yakalıyor ve hiçbir iz bırakmıyor; bozuk kayıtlar sessizce atlanır.",
        "Beklenen hata türünü yakalayın ve en azından loglayın.",
        imports=("import logging",),
        buggy='''def $fn(rows):
    parsed = []
    for row in rows:
        try:
            parsed.append(int(row["$col"]))
        except:  # <BUG>
            continue
    return parsed
''',
        clean='''def $fn(rows):
    parsed = []
    for row in rows:
        try:
            parsed.append(int(row["$col"]))
        except (KeyError, ValueError):
            logging.warning("Geçersiz satır atlandı: %r", row)
    return parsed
''',
    ),
    T(
        "swallowed_return_none", "bug_risk", "medium",
        "Hata sessizce yutuluyor",
        "Okuma sırasında oluşan her hata yakalanıp yok sayılıyor; dosya eksik veya bozuksa fonksiyon sessizce None döndürür ve sorun ileride anlaşılmaz bir yerde ortaya çıkar.",
        "Hatayı loglayıp yeniden fırlatın ya da açık bir varsayılan değer döndürün.",
        imports=("import logging",),
        buggy='''def $fn($path):
    try:
        with open($path, encoding="utf-8") as f:
            return f.read().strip()
    except Exception:  # <BUG>
        pass
''',
        clean='''def $fn($path):
    try:
        with open($path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        logging.exception("Dosya okunamadı: %s", $path)
        raise
''',
    ),
    T(
        "connection_not_closed", "performance", "medium",
        "Veritabanı bağlantısı kapatılmıyor",
        "Her çağrıda yeni bir bağlantı açılıyor ama kapatılmıyor; yük altında açık bağlantılar birikir (kaynak sızıntısı).",
        "Bağlantıyı with bloğuyla veya try/finally içinde kapatın.",
        imports=("import sqlite3", "from contextlib import closing"),
        buggy='''def $fn(db_path, $arg):
    conn = sqlite3.connect(db_path)  # <BUG>
    row = conn.execute("SELECT * FROM $table WHERE $col = ?", ($arg,)).fetchone()
    return row
''',
        clean='''def $fn(db_path, $arg):
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute("SELECT * FROM $table WHERE $col = ?", ($arg,)).fetchone()
''',
    ),
    T(
        "json_open_inline", "performance", "low",
        "Dosya kapatılmadan okunuyor",
        "open() sonucu doğrudan json.load'a veriliyor; dosya açık kalır ve kapanması çöp toplayıcıya bırakılır.",
        "with open(...) as f: json.load(f) kullanın.",
        imports=("import json",),
        buggy='''def $fn($path):
    $var = json.load(open($path))  # <BUG>
    return $var
''',
        clean='''def $fn($path):
    with open($path) as f:
        $var = json.load(f)
    return $var
''',
    ),
    T(
        "orm_n_plus_one", "performance", "medium",
        "Döngü içinde sorgu (N+1)",
        "Her sipariş için müşteri ayrı bir sorguyla çekiliyor; sipariş sayısı kadar veritabanı isteği yapılır.",
        "İlişkili kayıtları tek sorguda çekin (select_related veya IN sorgusu).",
        buggy='''def $fn(order_ids):
    result = []
    for order in Order.objects.filter(id__in=order_ids):
        customer = Customer.objects.get(id=order.customer_id)  # <BUG>
        result.append((order.id, customer.name))
    return result
''',
        clean='''def $fn(order_ids):
    orders = Order.objects.filter(id__in=order_ids).select_related("customer")
    return [(order.id, order.customer.name) for order in orders]
''',
    ),
    T(
        "http_in_loop", "performance", "medium",
        "Döngü içinde ayrı HTTP isteği",
        "Her id için servise ayrı bir istek atılıyor; liste büyüdükçe toplam süre doğrusal artar.",
        "Servisin toplu (batch) uç noktasını kullanın.",
        imports=("import httpx",),
        buggy='''def $fn(client: httpx.Client, ids):
    $items = []
    for item_id in ids:
        response = client.get(f"/$table/{item_id}", timeout=5)  # <BUG>
        $items.append(response.json())
    return $items
''',
        clean='''def $fn(client: httpx.Client, ids):
    response = client.get("/$table", params={"ids": ",".join(map(str, ids))}, timeout=5)
    return response.json()
''',
    ),
    T(
        "fstring_concat_loop", "performance", "low",
        "Döngüde string birleştirme",
        "Her adımda out değişkenine ekleme yapılıyor; her seferinde yeni bir string oluşturulduğu için uzun listelerde maliyet karesel artar.",
        "Satırları listede toplayıp ''.join(...) ile birleştirin.",
        buggy='''def $fn($items):
    out = ""
    for index, value in enumerate($items, start=1):
        out += f"{index}. {value:.2f}\\n"  # <BUG>
    return out
''',
        clean='''def $fn($items):
    return "".join(f"{index}. {value:.2f}\\n" for index, value in enumerate($items, start=1))
''',
    ),
    T(
        "eq_false", "readability", "low",
        "Gereksiz False karşılaştırması",
        "'== False' ile karşılaştırma gereksizdir; 'not' kullanmak daha okunur.",
        "'if not ...:' yazın.",
        buggy='''def $fn($store, $arg):
    if $store.exists($arg) == False:  # <BUG>
        raise KeyError($arg)
    return $store.get($arg)
''',
        clean='''def $fn($store, $arg):
    if not $store.exists($arg):
        raise KeyError($arg)
    return $store.get($arg)
''',
    ),
    T(
        "ne_none", "readability", "low",
        "None ile != karşılaştırması",
        "None kontrolü '!=' yerine 'is not' ile yapılmalı; '!=' özel __eq__ tanımlarında yanlış sonuç verebilir.",
        "'if $var is not None:' kullanın.",
        buggy='''def $fn($var, default):
    if $var != None:  # <BUG>
        return $var
    return default
''',
        clean='''def $fn($var, default):
    if $var is not None:
        return $var
    return default
''',
    ),
    T(
        "unbound_status", "bug_risk", "high",
        "Tanımsız kalabilen değişken (UnboundLocalError)",
        "Durum '$s1' veya '$s2' dışında bir değer olursa $var hiç atanmaz ve bu satırda UnboundLocalError oluşur.",
        "$var için koşullardan önce varsayılan bir değer atayın veya else dalı ekleyin.",
        buggy='''def $fn($arg):
    if $arg.status == "$s1":
        $var = "$label"
    elif $arg.status == "$s2":
        $var = "-"
    return f"{$arg.id}: {$var}"  # <BUG>
''',
        clean='''def $fn($arg):
    $var = "?"
    if $arg.status == "$s1":
        $var = "$label"
    elif $arg.status == "$s2":
        $var = "-"
    return f"{$arg.id}: {$var}"
''',
        slots={"s1": ["paid", "shipped", "pending"], "s2": ["cancelled", "refunded", "failed"],
               "arg": ["order", "job", "ticket", "payment", "task"]},
    ),
    T(
        "zero_division_ratio", "bug_risk", "medium",
        "Sıfıra bölme riski",
        "$items boşsa total sıfır olur ve oran hesaplanırken ZeroDivisionError oluşur.",
        "Bölmeden önce total'ın sıfır olup olmadığını kontrol edin.",
        buggy='''def $fn($items):
    total = len($items)
    failed = sum(1 for r in $items if r["status"] == "failed")
    return round(failed / total * 100, 1)  # <BUG>
''',
        clean='''def $fn($items):
    total = len($items)
    if total == 0:
        return 0.0
    failed = sum(1 for r in $items if r["status"] == "failed")
    return round(failed / total * 100, 1)
''',
    ),
    T(
        "regex_match_none", "bug_risk", "medium",
        "re.match sonucu kontrol edilmiyor",
        "Desen eşleşmezse re.match None döndürür ve .group() çağrısı AttributeError fırlatır.",
        "Eşleşmenin None olup olmadığını kontrol edin.",
        imports=("import re",),
        buggy='''def $fn(text):
    match = re.match(r"$regex", text)
    return match.group(0)  # <BUG>
''',
        clean='''def $fn(text):
    match = re.match(r"$regex", text)
    return match.group(0) if match else None
''',
    ),
    T(
        "last_index", "bug_risk", "high",
        "Liste sınırı aşılıyor (IndexError)",
        "Listenin son elemanı len($items) - 1 indeksindedir; $items[len($items)] her zaman IndexError fırlatır.",
        "Son eleman için $items[-1] kullanın.",
        buggy='''def $fn($items):
    if not $items:
        return None
    return $items[len($items)]  # <BUG>
''',
        clean='''def $fn($items):
    if not $items:
        return None
    return $items[-1]
''',
    ),
    # ------------------------------------------------------------------ yeni türler: security
    T(
        "ssrf", "security", "high",
        "SSRF: kullanıcının verdiği adrese sunucudan istek",
        "Sunucu, kullanıcıdan gelen $arg adresine doğrudan istek atıyor; saldırgan iç ağdaki servislere (ör. 169.254.169.254) erişebilir.",
        "Adresin alan adını bir izin listesiyle doğrulayın ve iç IP adreslerini engelleyin.",
        imports=("import httpx", "from urllib.parse import urlparse"),
        buggy='''def $fn($arg):
    response = httpx.get($arg, timeout=5, follow_redirects=True)  # <BUG>
    return {"status": response.status_code, "size": len(response.content)}
''',
        clean='''def $fn($arg):
    if urlparse($arg).hostname not in {"cdn.example.com", "images.example.com"}:
        raise ValueError("Bu adrese istek atılamaz")
    response = httpx.get($arg, timeout=5)
    return {"status": response.status_code, "size": len(response.content)}
''',
        slots={"arg": ["url", "image_url", "webhook_url", "callback_url", "target"]},
    ),
    T(
        "open_redirect", "security", "medium",
        "Açık yönlendirme (open redirect)",
        "Kullanıcı, query parametresindeki $arg adresine kontrolsüz yönlendiriliyor; saldırgan güvenilir görünen linklerle oltalama sitesine yönlendirebilir.",
        "Sadece site içi göreli yollara izin verin ('/' ile başlayan, '//' ile başlamayan).",
        imports=("from fastapi.responses import RedirectResponse",),
        buggy='''def $fn(request):
    $arg = request.query_params.get("next", "/")
    return RedirectResponse($arg)  # <BUG>
''',
        clean='''def $fn(request):
    $arg = request.query_params.get("next", "/")
    if not $arg.startswith("/") or $arg.startswith("//"):
        $arg = "/"
    return RedirectResponse($arg)
''',
        slots={"arg": ["next_url", "redirect_to", "return_url", "target"]},
    ),
    T(
        "xss_html", "security", "high",
        "XSS: kullanıcı girdisi HTML'e kaçışsız ekleniyor",
        "$arg değeri HTML yanıtına olduğu gibi yazılıyor; içine <script> koyan biri başka kullanıcıların tarayıcısında kod çalıştırabilir.",
        "Değeri html.escape ile kaçışlayın veya otomatik kaçış yapan bir şablon motoru kullanın.",
        imports=("import html", "from fastapi.responses import HTMLResponse"),
        buggy='''def $fn($arg: str):
    return HTMLResponse(f"<h1>Sonuçlar: {$arg}</h1>")  # <BUG>
''',
        clean='''def $fn($arg: str):
    return HTMLResponse(f"<h1>Sonuçlar: {html.escape($arg)}</h1>")
''',
        slots={"arg": ["query", "name", "comment", "title", "search"]},
    ),
    T(
        "tempfile_mktemp", "security", "medium",
        "Güvensiz geçici dosya (mktemp)",
        "tempfile.mktemp sadece bir ad üretir, dosyayı oluşturmaz; arada başka bir süreç aynı adla dosya veya link oluşturabilir (yarış durumu).",
        "tempfile.NamedTemporaryFile veya tempfile.mkstemp kullanın.",
        imports=("import tempfile",),
        buggy='''def $fn(content: bytes):
    tmp_path = tempfile.mktemp(suffix=".tmp")  # <BUG>
    with open(tmp_path, "wb") as f:
        f.write(content)
    return tmp_path
''',
        clean='''def $fn(content: bytes):
    with tempfile.NamedTemporaryFile(suffix=".tmp", delete=False) as f:
        f.write(content)
    return f.name
''',
    ),
    T(
        "chmod_world_writable", "security", "medium",
        "Dosyaya herkese açık izin (0o777)",
        "Dosya herkes için okunur, yazılır ve çalıştırılır yapılıyor; sistemdeki her kullanıcı içeriği değiştirebilir.",
        "Sadece gereken izni verin, örn. os.chmod($path, 0o600).",
        imports=("import os",),
        buggy='''def $fn($path, data):
    with open($path, "w") as f:
        f.write(data)
    os.chmod($path, 0o777)  # <BUG>
''',
        clean='''def $fn($path, data):
    with open($path, "w") as f:
        f.write(data)
    os.chmod($path, 0o600)
''',
    ),
    T(
        "debug_in_production", "security", "medium",
        "Uygulama debug modunda ve dışa açık çalışıyor",
        "debug=True ile hata sayfaları kaynak kodu ve ortam bilgilerini gösterir; Flask'ta etkileşimli hata konsolu uzaktan kod çalıştırmaya izin verir.",
        "debug ayarını ortam değişkenine bağlayın ve üretimde kapalı tutun.",
        imports=("import os",),
        buggy='''def $fn(app):
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=True)  # <BUG>
''',
        clean='''def $fn(app):
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("APP_DEBUG") == "1")
''',
    ),
    T(
        "cors_wildcard", "security", "medium",
        "CORS her kaynağa kimlik bilgisiyle açık",
        "allow_origins=[\"*\"] ile allow_credentials=True birlikte kullanılıyor; herhangi bir site kullanıcının oturumuyla API'ye istek atabilir.",
        "İzin verilen kaynakları açıkça listeleyin.",
        imports=("from fastapi.middleware.cors import CORSMiddleware",),
        buggy='''def $fn(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # <BUG>
        allow_credentials=True,
        allow_methods=["*"],
    )
''',
        clean='''def $fn(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://app.example.com"],
        allow_credentials=True,
        allow_methods=["GET", "POST"],
    )
''',
    ),
    # ------------------------------------------------------------------ yeni türler: bug_risk
    T(
        "return_in_finally", "bug_risk", "high",
        "finally içinde return hatayı yutuyor",
        "finally bloğundaki return, try içinde oluşan hatayı tamamen bastırır; çağıran taraf güncellemenin başarısız olduğunu hiç öğrenemez.",
        "return'ü finally dışına taşıyın; finally sadece temizlik yapsın.",
        buggy='''def $fn(conn, $arg):
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE $table SET status = 'done' WHERE id = ?", ($arg,))
        conn.commit()
    finally:
        cursor.close()
        return True  # <BUG>
''',
        clean='''def $fn(conn, $arg):
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE $table SET status = 'done' WHERE id = ?", ($arg,))
        conn.commit()
    finally:
        cursor.close()
    return True
''',
        slots={"arg": ["item_id", "job_id", "task_id", "record_id"]},
    ),
    T(
        "float_equality", "bug_risk", "medium",
        "Ondalıklı sayılar == ile karşılaştırılıyor",
        "Kayan noktalı sayılarda yuvarlama hatası olur (0.1 + 0.2 != 0.3); ağırlıkların toplamı 1 olsa bile karşılaştırma False dönebilir.",
        "math.isclose(progress, 1.0) kullanın.",
        imports=("import math",),
        buggy='''def $fn(steps):
    progress = sum(step.weight for step in steps if step.done)
    if progress == 1.0:  # <BUG>
        return "completed"
    return "in_progress"
''',
        clean='''def $fn(steps):
    progress = sum(step.weight for step in steps if step.done)
    if math.isclose(progress, 1.0):
        return "completed"
    return "in_progress"
''',
    ),
    T(
        "missing_await", "bug_risk", "high",
        "await unutulmuş",
        "Asenkron metot await edilmeden çağrılıyor; istek hiç gönderilmez ve response değişkenine sonuç yerine coroutine nesnesi atanır.",
        "Çağrının başına await ekleyin.",
        buggy='''async def $fn(client, $arg):
    response = client.get(f"/api/$table/{$arg}")  # <BUG>
    return response.json()
''',
        clean='''async def $fn(client, $arg):
    response = await client.get(f"/api/$table/{$arg}")
    return response.json()
''',
    ),
    T(
        "unreachable_except", "bug_risk", "medium",
        "Ulaşılamayan except bloğu",
        "except Exception önce geldiği için alttaki except $exc bloğu hiçbir zaman çalışmaz; bozuk girdi için planlanan davranış devre dışı kalır.",
        "Özel hata türünü genel except Exception'dan önce yakalayın.",
        imports=("import json", "import logging"),
        buggy='''def $fn(raw):
    try:
        return json.loads(raw)
    except Exception:
        logging.exception("Beklenmeyen hata")
        raise
    except $exc:  # <BUG>
        return {}
''',
        clean='''def $fn(raw):
    try:
        return json.loads(raw)
    except $exc:
        return {}
    except Exception:
        logging.exception("Beklenmeyen hata")
        raise
''',
        slots={"exc": ["json.JSONDecodeError", "ValueError"]},
    ),
    T(
        "naive_aware_datetime", "bug_risk", "medium",
        "Saat dilimli ve saat dilimsiz tarih karşılaştırılıyor",
        "$var saat dilimli (UTC) iken datetime.now() saat dilimsiz; ikisini karşılaştırmak TypeError fırlatır.",
        "datetime.now(timezone.utc) kullanın.",
        imports=("from datetime import datetime, timezone",),
        buggy='''def $fn($arg):
    $var = datetime.fromisoformat($arg["$var"]).astimezone(timezone.utc)
    return datetime.now() > $var  # <BUG>
''',
        clean='''def $fn($arg):
    $var = datetime.fromisoformat($arg["$var"]).astimezone(timezone.utc)
    return datetime.now(timezone.utc) > $var
''',
        slots={"var": ["expires_at", "deadline", "valid_until"], "arg": ["token", "session", "invite", "coupon"]},
    ),
    T(
        "unbounded_retry", "bug_risk", "medium",
        "Sınırsız yeniden deneme döngüsü",
        "Servis hiç cevap vermezse döngü sonsuza kadar döner ve hiç beklemeden sürekli istek atar.",
        "Deneme sayısını sınırlayın ve denemeler arasında artan bekleme ekleyin.",
        imports=("import time", "import httpx"),
        buggy='''def $fn(url):
    while True:  # <BUG>
        try:
            return httpx.get(url, timeout=5).json()
        except httpx.HTTPError:
            continue
''',
        clean='''def $fn(url, attempts=3):
    for attempt in range(attempts):
        try:
            return httpx.get(url, timeout=5).json()
        except httpx.HTTPError:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)
''',
    ),
    T(
        "default_evaluated_once", "bug_risk", "medium",
        "Varsayılan değer bir kez hesaplanıyor",
        "datetime.now() varsayılan argümanda; fonksiyon tanımlanırken bir kez çalışır ve sonraki tüm çağrılar aynı eski zamanı kullanır.",
        "Varsayılanı None yapıp fonksiyon içinde datetime.now() çağırın.",
        imports=("from datetime import datetime",),
        buggy='''def $fn($arg, created_at=datetime.now()):  # <BUG>
    return {"$col": $arg, "created_at": created_at.isoformat()}
''',
        clean='''def $fn($arg, created_at=None):
    created_at = created_at or datetime.now()
    return {"$col": $arg, "created_at": created_at.isoformat()}
''',
    ),
    # ------------------------------------------------------------------ yeni türler: performance
    T(
        "blocking_sleep_async", "performance", "high",
        "Async fonksiyonda time.sleep",
        "time.sleep olay döngüsünü (event loop) bloklar; bekleme süresince sunucu başka hiçbir isteğe cevap veremez.",
        "await asyncio.sleep(...) kullanın.",
        imports=("import asyncio", "import time"),
        buggy='''async def $fn(client, $arg):
    for attempt in range(3):
        response = await client.post("/$table", json={"id": $arg})
        if response.status_code < 500:
            return response.json()
        time.sleep(2 ** attempt)  # <BUG>
    raise RuntimeError("servis cevap vermedi")
''',
        clean='''async def $fn(client, $arg):
    for attempt in range(3):
        response = await client.post("/$table", json={"id": $arg})
        if response.status_code < 500:
            return response.json()
        await asyncio.sleep(2 ** attempt)
    raise RuntimeError("servis cevap vermedi")
''',
    ),
    T(
        "list_pop_front", "performance", "medium",
        "Liste başından eleman çıkarma (pop(0))",
        "list.pop(0) her seferinde kalan tüm elemanları kaydırır (O(n)); kuyruk büyüdükçe döngü karesel yavaşlar.",
        "collections.deque kullanıp popleft() çağırın.",
        imports=("from collections import deque",),
        buggy='''def $fn(start, graph):
    queue, seen = [start], {start}
    while queue:
        node = queue.pop(0)  # <BUG>
        for neighbor in graph.get(node, []):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(neighbor)
    return seen
''',
        clean='''def $fn(start, graph):
    queue, seen = deque([start]), {start}
    while queue:
        node = queue.popleft()
        for neighbor in graph.get(node, []):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(neighbor)
    return seen
''',
    ),
    T(
        "sort_in_loop", "performance", "medium",
        "Döngü içinde her seferinde sıralama",
        "Aynı liste her adımda yeniden sıralanıyor; gereksiz yere n log n maliyet döngü sayısı kadar tekrarlanır.",
        "Listeyi döngüden önce bir kez sıralayın.",
        buggy='''def $fn($items, limits):
    result = {}
    for name, limit in limits.items():
        top = sorted($items, reverse=True)[:limit]  # <BUG>
        result[name] = sum(top)
    return result
''',
        clean='''def $fn($items, limits):
    ordered = sorted($items, reverse=True)
    return {name: sum(ordered[:limit]) for name, limit in limits.items()}
''',
    ),
    T(
        "readlines_count", "performance", "low",
        "Satır saymak için tüm dosya belleğe alınıyor",
        "readlines() dosyanın tamamını belleğe yükler; büyük log dosyalarında gereksiz bellek harcar.",
        "Dosya üzerinde satır satır dönün: sum(1 for _ in f)",
        buggy='''def $fn($path):
    with open($path) as f:
        return len(f.readlines())  # <BUG>
''',
        clean='''def $fn($path):
    with open($path) as f:
        return sum(1 for _ in f)
''',
    ),
    # ------------------------------------------------------------------ yeni türler: readability
    T(
        "builtin_shadow", "readability", "low",
        "Yerleşik fonksiyon adı değişken olarak kullanılıyor",
        "'$builtin' adı Python'un yerleşik fonksiyonunu gölgeliyor; kod yanıltıcı olur ve aynı kapsamda $builtin() çağrılırsa hata verir.",
        "Değişkene daha açıklayıcı bir ad verin.",
        buggy='''def $fn($items):
    $builtin = [value for value in $items if value is not None]  # <BUG>
    return sorted($builtin)
''',
        clean='''def $fn($items):
    present = [value for value in $items if value is not None]
    return sorted(present)
''',
        slots={"builtin": ["list", "filter", "sum", "max", "id", "type", "input"]},
    ),
    T(
        "redundant_bool_return", "readability", "low",
        "Gereksiz if/else ile True/False döndürme",
        "Koşulun kendisi zaten bool değer; if/else ile True/False döndürmek kodu gereksiz uzatıyor.",
        "Doğrudan 'return <koşul>' yazın.",
        buggy='''def $fn($arg):
    if $arg.$flag1 and not $arg.$flag2:  # <BUG>
        return True
    else:
        return False
''',
        clean='''def $fn($arg):
    return $arg.$flag1 and not $arg.$flag2
''',
        slots={"arg": ["user", "account", "customer", "member"]},
    ),
]


# Tüm şablonlarda ortak kullanılan rastgele ad havuzları
VERBS = ["get", "load", "fetch", "find", "update", "delete", "save", "compute", "build", "parse",
         "sync", "process", "export", "read", "check", "collect", "resolve", "apply", "merge", "format"]
NOUNS = ["user", "order", "invoice", "product", "report", "session", "account", "payment", "record",
         "item", "customer", "ticket", "profile", "config", "event", "message", "price", "stock", "cart", "token"]
SLOT_POOLS: dict[str, list[str]] = {
    "arg": ["user_id", "name", "email", "query", "payload", "data", "raw", "value", "key", "username", "host", "filename", "text"],
    "table": ["users", "orders", "invoices", "products", "sessions", "accounts", "payments", "customers", "tickets"],
    "col": ["id", "name", "email", "status", "owner", "code", "username"],
    "cmd": ["ping -c 1", "nslookup", "git clone", "convert", "tar -xzf", "curl -s", "ls -la"],
    "items": ["items", "values", "numbers", "scores", "prices", "rows", "records", "amounts"],
    "var": ["discount", "rate", "result", "user", "record", "flag", "enabled", "value", "entry", "config"],
    "acc": ["bucket", "acc", "seen", "cache", "results", "history"],
    "path": ["path", "filename", "config_path", "file_path", "src"],
    "store": ["users", "cache", "registry", "sessions", "lookup"],
    "flag1": ["is_premium", "is_admin", "vip", "has_coupon", "is_partner"],
    "flag2": ["is_student", "is_member", "first_order", "is_employee", "newsletter"],
    "secretname": ["api_key", "token", "secret", "password", "access_key", "db_password"],
    "secretenv": ["API_KEY", "SERVICE_TOKEN", "APP_SECRET", "DB_PASSWORD", "ACCESS_KEY"],
    "secretvalue": ["sk_live_51HxZ2a9f8e7d6c5b4", "a1b2c3d4e5f6-prod-secret", "ghp_9f8e7d6c5b4a3b2c1d0e",
                    "Sup3rS3cret!2026", "AKIAIOSFODNN7EXAMPLE"],
    "regex": [r"\berror\b", r"^\d{4}-\d{2}-\d{2}", r"user=(\w+)", r"[A-Z]{3}-\d+", r"timeout"],
    "label": ["active", "enabled", "premium", "verified", "ok"],
}
