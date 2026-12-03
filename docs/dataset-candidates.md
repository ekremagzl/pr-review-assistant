# Test Veri Seti: Aday Depolar

> **Güncelleme (1 Aralık 2026):** Gerçek veriyle eğitim ve gerçek PR'larla test için hazır veri seti adayları
> bu belgenin sonuna eklendi (bölüm: **İP3: Gerçek veri seti adayları**).
> Aşağıdaki İP1 planı (kendi eklediğimiz hatalarla test seti) İP2'de `eval/` altında 10 PR / 33 hata olarak uygulandı.

**Durum:** İP1, depo seçimi başladı. Son seçim İP2'nin ilk haftasında yapılacak.
**Hedef:** 3–5 depo · 40–50 PR · ~100 bilerek eklenmiş hata (ayrıntılar: [architecture.md §8](architecture.md#8-deney-tasarımı))

## Seçim ölçütleri

1. **Lisans:** MIT, Apache-2.0 veya BSD gibi değiştirip yayımlamaya izin veren bir lisans.
2. **Boyut:** Orta büyüklükte. Kaynak kod (test/doküman hariç) yaklaşık 10–30 dosya; RAG indekslemesi hızlı, ama dosyalar arası ilişki kurulabilecek kadar büyük.
3. **Dosyalar arası çağrılar:** Fonksiyonların başka modüllerdeki fonksiyonları çağırması. `needs_context` tipindeki hatalar (başka dosyaya bakmadan anlaşılmayan) ancak böyle depolarda üretilebilir; RAG'ın etkisi bu hatalarda ölçülecek.
4. **Kategori çeşitliliği:** Dört kategoriye (hata riski, güvenlik, performans, okunabilirlik) doğal olarak hata eklenebilmeli.
5. **Aktif ve tanınmış:** Bakımı süren, iyi yazılmış kod. Böylece eklenen hatalar dışında modelin "gerçek" sorun bulma ihtimali düşük olur.

## Kısa liste

Veriler GitHub API'sinden alınmıştır (8 Kasım 2026).

| Depo | Lisans | Kaynak .py dosyası* | Yıldız | Neden uygun? |
|---|---|---|---|---|
| [arrow-py/arrow](https://github.com/arrow-py/arrow) | Apache-2.0 | 10 | 9,0K | Tarih/saat dilimi mantığı: sınır durumları ve **hata riski** için zengin; `parser` ↔ `arrow` ↔ `locales` arasında yoğun çağrı |
| [marshmallow-code/marshmallow](https://github.com/marshmallow-code/marshmallow) | MIT | 15 | 7,2K | Doğrulama/serileştirme: eksik doğrulama (**güvenlik**) ve `schema` ↔ `fields` ↔ `validate` bağımlılıkları |
| [simonw/sqlite-utils](https://github.com/simonw/sqlite-utils) | Apache-2.0 | 10 | 2,2K | SQL üretimi: **SQL injection** ve sorgu **performansı** hataları için doğal ortam |
| [jazzband/tablib](https://github.com/jazzband/tablib) | MIT | 28 | 4,8K | Çok formatlı içe/dışa aktarım: format modülleri ortak çekirdeği çağırıyor; **performans** ve **okunabilirlik** |
| [psf/requests](https://github.com/psf/requests) | Apache-2.0 | 20 | 54,7K | HTTP istemcisi: TLS doğrulama, yönlendirme, kimlik bilgisi sızıntısı gibi **güvenlik** hataları; model bu kodu iyi tanıyor olabilir (bkz. riskler) |

\* `tests/`, `docs/`, `examples/` klasörleri hariç.

**Yedekler:** [fastapi/typer](https://github.com/fastapi/typer) (MIT), [pallets/click](https://github.com/pallets/click) (BSD-3), [encode/httpx](https://github.com/encode/httpx) (BSD-3).

**Önerilen başlangıç:** arrow, marshmallow, sqlite-utils, tablib. Dört kategoriyi dengeli şekilde kapsıyorlar.

## Riskler

- **Ezber riski:** Çok popüler depoların (özellikle `requests`) kodu modelin eğitim verisinde yer alıyor olabilir. Bu, modelin "orijinal" kodu tanıyıp değişikliği fark etmesini kolaylaştırabilir. Daha az bilinen bir depo (ör. `sqlite-utils`, `tablib`) ile karşılaştırma yapılması bu etkiyi görmeyi sağlar.
- **Gerçek hatalar:** Eklenmeyen ama gerçekten var olan bir hata bulunursa bu yanlış alarm sayılmamalı; elle kontrol edilip not edilmeli.

## Hata ekleme süreci (İP2)

1. Depo fork'lanır, belirli bir commit sabitlenir (`base_commit`).
2. Her PR için yeni bir dal açılır; gerçekçi bir değişiklik (yeni özellik, refactor) yapılır ve içine 1–4 hata eklenir.
3. Doğru cevap JSON'u yazılır: `file`, `line`, `category`, `severity`, `description`, `needs_context`.
4. Diff `git diff base_commit..dal` ile üretilir. Değerlendirme GitHub'a PR açmadan, diff'ler üzerinden `eval/` scriptleriyle çalışır.
5. Hataların yaklaşık üçte biri `needs_context: true` olmalı (RAG etkisini ölçmek için).

Haftalık hedef: ~15 PR (İP2'nin 3 haftasında 45 PR).

---

## İP3: Gerçek veri seti adayları

**Tarih:** 1 Aralık 2026. **Neden:** İP2'de model sentetik (şablon) veriyle eğitildi ve eğitimde görmediği hata türlerinde
zayıf kaldı (C2: görülmeyen tür recall %27). İP2 sunumunda danışman RAG'ı zorunlu gördü. Bu yüzden İP3'te
(1) gerçek PR'lardan, RAG'ın etkisini ölçebilecek bir test seti ve (2) gerçek hatalardan, mümkünse repo bağlamıyla
bir eğitim seti kurulacak.

**Nasıl arandı:** Hugging Face Datasets'te 28 arama terimi (ör. `code review`, `bug fix python`, `python vulnerab`,
`defect prediction`, `swe-rebench`, `bugsinpy`), sonuçlar indirme sayısına göre sıralandı (272 sonuç).
Hugging Face'te olmayanlar için makale ve Zenodo araması yapıldı. Her adayın kartı ya da makalesi okundu;
bazılarından örnek satır çekildi. Hiçbir veri seti indirilmedi; repo listeleri yalnızca ilgili sütun okunarak çıkarıldı.

### Değerlendirme ölçütleri

| # | Soru |
|---|---|
| 1 | Dil Python mı? Çok dilliyse Python kısmı ne kadar? |
| 2 | Etiket satır seviyesinde mi (dosya/fonksiyon değil)? |
| 3 | Etikette ne var: sadece "hatalı" mı, açıklama/kategori de mi? |
| 4 | Diff ve `base_commit` var mı? (RAG için repo o anki haliyle indirilebilmeli) |
| 5 | Etiketi kim koydu: insan mı, otomatik mi? Gürültü oranı? |
| 6 | Lisans eğitime izin veriyor mu? |
| 7 | Boyut ve repo çeşitliliği |
| 8 | Tarih: model (Qwen2.5, 2024) bu kodu ön eğitimde görmüş olabilir mi? (bulaşma / contamination) |

### Seçilenler

**Test (gerçek PR, RAG'lı ve RAG'sız karşılaştırma):**

| Veri seti | Python | İçerik | Not |
|---|---|---|---|
| [foundry-ai/swe-prbench](https://huggingface.co/datasets/foundry-ai/swe-prbench) | 242 / 350 PR, 42 repo | Gerçek insan inceleme yorumları, dosya + satır. Kanıtın yerine göre sınıf: diff'te (232), aynı dosyada (75), başka dosyada (43) | 2026 PR'ları, bulaşma riski düşük. `base_commit` var. CC-BY-4.0. Makalenin bulgusu: denenen 8 modelin hepsi bağlam arttıkça kötüleşti; RAG'ın bunu aşıp aşmadığı ölçülecek |
| [rghosh8/cr-bench-verified](https://huggingface.co/datasets/rghosh8/cr-bench-verified) | 174 kayıt, 11 repo | Hatayı **getiren** PR numarası, hata açıklaması, kategori, önem | Görevimizin birebir aynısı. Repoların hepsi SWE-bench reposu (django, sympy…): kodu model büyük ihtimalle görmüş, sınırlılık olarak raporlanmalı |

**Eğitim:**

| Rol | Veri seti | Boyut (Python) | Not |
|---|---|---|---|
| Mantık hataları | [nebius/SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench) | 27.878 kayıt, 3.468 repo | Issue + düzeltme yaması + `base_commit`; her kayıtta repo lisansı. SWE-bench-extra'nın büyütülmüş hali (onun yerine kullanılır). Yeni özellik istekleri filtrelenmeli |
| Mantık hataları (küçük) | [Nadav-Timor/PyPiBugs](https://huggingface.co/datasets/Nadav-Timor/PyPiBugs) | 2.436 kayıt, 1.474 repo | Allamanis vd. 2021; hata yeri token seviyesinde kesin. Lisans "other", kontrol edilecek |
| RAG bağlamı + kesin etiket | [SWE-bench/SWE-smith-py](https://huggingface.co/datasets/SWE-bench/SWE-smith-py) | 50.908 kayıt, 131 repo | Gerçek repo, **otomatik eklenmiş** hata (yarı gerçek). MIT |
| Güvenlik | [hitoshura25/cvefixes](https://huggingface.co/datasets/hitoshura25/cvefixes) | 920 kayıt, 413 repo | Gerçek CVE, CWE türü, önem, hatalı/düzeltilmiş kod |
| Güvenlik | [PyVul](https://github.com/billquan/PyVul) | 1.157 açık | Etiketler LLM ile temizlenmiş (makale: fonksiyon seviyesinde %94). Hugging Face'te değil; henüz kontrol edilmedi |
| İnsan yorum dili, "sorun yok" örnekleri | [ronantakizawa/github-codereview](https://huggingface.co/datasets/ronantakizawa/github-codereview) | 87.536 kayıt, 298 repo | Sıkı filtre şart: örneklerde yapay zeka botu biçiminde yorumlar ve yanlış etiketlenmiş yorumlar (övgünün `bug` olması) görüldü. Kod ~50 satırlık parça. Lisans "other" |

**Yedek:** [ContextCRBench](https://arxiv.org/abs/2511.07017) (67.910 kayıt, 9 dil, satır seviyesinde hata yeri ve bağlam; Python payı doğrulanmadı),
[Defectors](https://zenodo.org/records/7708984) (24 Python projesi, satır numaralı, SZZ ile etiketli, gürültülü),
[TSSB-3M](https://huggingface.co/datasets/zirui3/TSSB-3M-ext) (3 milyon tek satırlık düzeltme, çok gürültülü),
[Suzhen/SWE-Review-Chat](https://huggingface.co/datasets/Suzhen/SWE-Review-Chat) (1 milyon PR konuşması, işlemesi pahalı),
[BeetleBox](https://huggingface.co/datasets/bug-localization/BeetleBox) ve [icmlbenchname/bug-localization](https://huggingface.co/datasets/icmlbenchname/bug-localization) (dosya seviyesi).

### Elenenler

| Veri seti | Neden |
|---|---|
| Riskingbro/Defects4J | Java |
| colin/PrimeVul, ods01/BigVul, alexv26/GNNVulDatasets | C/C++. GNNVul'un eğitim kısmı yapay olarak %50/50'ye çoğaltılmış |
| amazeng-co/git-jit-defects | Commit seviyesinde etiket, diff yok |
| liodon-ai/gemma4-code-review-instruct | github-codereview'dan türetilmiş (tekrar); `<think>` metinleri LLM üretimi |
| SWE-bench/SWE-bench | 12 repo, çok ünlü; %92'si CR-Bench test repolarında (aşağıya bak) |
| SWE-Gym | 11 repo, SWE-rebench'in kapsadığı yapı |
| hitoshura25/crossvul | Python kısmı 492 kayıt, CVEfixes ile büyük ölçüde örtüşüyor |
| S-AIR-L/PyCode-Vul | Hugging Face dönüştürmesi hatalı, repo listesi alınamadı; ilk örnek CWE'si "UNKNOWN" bir test fonksiyonu |
| Microsoft CodeReviewer (Zenodo) | 2022, 9 dil, gürültülü olduğu biliniyor |
| ronantakizawa/codereview-bench | github-codereview'dan türetilmiş |
| Muennighoff/python-bugs, lutaoyan/CRBench, nasirhm/reposvul | Kart yok / bulunamadı |
| Tomo-Melb/CodeReviewQA, rufimelo/bugsinpy | Erişim izni gerekiyor (gerekirse başvurulur) |
| whitney-ai/code-review-rl, code-review-bench | Çok küçük ya da farklı amaçlı |

### Repo çakışması (sızıntı kontrolü)

Test repolarının kodu eğitimde görülürse sonuçlar olduğundan iyi çıkar. Bu yüzden iki test setinin repoları
eğitim verisinden **tamamen** çıkarılacak. Kontrol 1 Aralık 2026'da yapıldı (repo adları `sahip/repo` biçimine
getirilip karşılaştırıldı). İki test seti birbiriyle çakışmıyor.

| Eğitim adayı | Toplam kayıt | Çıkarılacak | Kayıp |
|---|---|---|---|
| SWE-rebench | 27.878 | 2.278 | %8,2 |
| SWE-bench-extra | 6.376 | 36 | %0,6 |
| SWE-smith-py | 50.908 | 1.629 | %3,2 |
| github-codereview (Python) | 87.536 | 9.520 | %10,9 |
| CVEfixes (Python) | 920 | 14 | %1,5 |
| PyPIBugs | 2.436 | 0 | %0 |
| SWE-Gym | 2.438 | 145 | %5,9 |
| SWE-bench | 2.519 | 2.322 | %92,2 → elendi |

**Dışlanacak repolar (53):**

SWE-PRBench (Python, 42): `autogluon/autogluon`, `aws/serverless-application-model`, `boto/boto3`, `chia-network/chia-blockchain`, `confident-ai/deepeval`, `cupy/cupy`, `dagster-io/dagster`, `dask/dask`, `dbcli/mycli`, `deepchem/deepchem`, `espnet/espnet`, `falconry/falcon`, `huggingface/accelerate`, `json-schema-org/json-schema-test-suite`, `kedro-org/kedro`, `kornia/kornia`, `kubeflow/kale`, `lightning-ai/litgpt`, `livekit/agents`, `netflix/metaflow`, `numba/numba`, `optuna/optuna`, `pipecat-ai/pipecat`, `prowler-cloud/prowler`, `pyodide/pyodide`, `pypa/pip`, `qutebrowser/qutebrowser`, `rapptz/discord.py`, `redis/redis-py`, `scipy/scipy`, `simonw/datasette`, `sissbruecker/linkding`, `sktime/sktime`, `spyder-ide/spyder`, `sqlfluff/sqlfluff`, `statsmodels/statsmodels`, `treeverse/dvc`, `triton-inference-server/server`, `unit8co/darts`, `vega/altair`, `vibrantlabsai/ragas`, `xorbitsai/inference`

CR-Bench (11): `astropy/astropy`, `django/django`, `matplotlib/matplotlib`, `pallets/flask`, `psf/requests`, `pydata/xarray`, `pylint-dev/pylint`, `pytest-dev/pytest`, `scikit-learn/scikit-learn`, `sphinx-doc/sphinx`, `sympy/sympy`

Not: İP1 kısa listesindeki `psf/requests` CR-Bench'te de var.

### Sınırlılıklar ve açık işler

- **Fork'lar yakalanmadı:** karşılaştırma sadece repo adıyla yapıldı; aynı kod başka bir ad altında (fork) duruyorsa görünmedi.
- **Eğitim setleri arasında tekrar:** SWE-bench-extra büyük ihtimalle SWE-rebench'in içinde; ikisi birlikte kullanılırsa `instance_id` ile ayıklanmalı (öneri: sadece SWE-rebench).
- **Kontrol edilmedi:** PyVul ve Defectors (indirme gerekiyor), ContextCRBench'in Python payı.
- **Lisans:** github-codereview ve PyPIBugs "other"; kullanmadan önce doğrulanmalı.
- **Etiketleme:** bu kaynakların hiçbiri bizim şemamızda (kategori, önem, Türkçe açıklama) değil. Öğretmen modelle çevrilecek; Gemini'nin kullanım şartlarında çıktıların model eğitiminde kullanılmasına dair bir kısıt olup olmadığı kontrol edilmeli.
