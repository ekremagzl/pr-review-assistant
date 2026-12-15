# Proje hafızası

Claude'un oturumlar arasında tuttuğu notların depodaki kopyası (15 Aralık 2026). Her dosya tek bir konuyu anlatır; [[ad]] biçimindeki bağlantılar aynı klasördeki `ad.md` dosyasını gösterir.
Önce kökteki `CLAUDE.md` okunur; bu klasör ayrıntı içindir. Tarihli notlar yazıldıkları günü anlatır; güncel durum için `CLAUDE.md` esastır.

- [Code-writing mode](mentor-mode-no-code.md) — İP1 Claude wrote code; İP2 from 2026-11-28 Claude writes again (deadline), explains each part
- [Advisor feedback: local LLM](advisor-feedback-local-llm.md) — 2026-11-10 danışman yerel LLM + fine-tuning istedi, Gemini'ye fark sordu; İP2 durumu ve A/B/C1 sonuçları
- [İP2 yapılacaklar 30 Kasım](ip2-todo-2026-11-30.md) — "nerede kaldık" cevabı: demo, gösterim akışı + konuşma notları (rapor/slayt YOK), soru-cevap, commit (onayla); ana model C2
- [Advisor feedback: RAG](advisor-feedback-rag.md) — 2026-12-01 İP2 sunumu: "RAG yoksa projenin anlamı yok"; RAG'sız ve RAG'lı çıktı yan yana istendi — sıradaki iş bu
- [İş paketlerini takip et](track-work-packages.md) — belgedeki İP maddelerine göre ilerle, kayan maddeyi baştan söyle
- [İP3 teslim 22 Aralık](ip3-deadline-2026-12-22.md) — takvim, v5 kapıları; bekleyen AWS oturumu (panel, log düzeltmesi, alarm, görüntüler) ve push
- [Resmi proje belgesi](official-project-document.md) — docx yeri, İP3 maddeleri; kullanıcının önceliği: doğruluğu yüksek model (2026-12-03)
- [Onaylanan yol: Kaggle ölçümü önce](optimized-path-kaggle-bench.md) — Kaggle bitti, hiçbiri geçmedi; 4 Ara kullanıcı "yeni sette karar ver" dedi; Bölüm 1, 2, 3 bitti ve commit edildi (27aae4f); etiket kontrolü 10/10; 10 Ara karar: ana model gpt-oss:20b (kural; hedefler tutmadı), bot ayarlandı, commit 12873c2+fca6aa6; Docker hazır 63de94c; AWS kota 11 Ara onaylandı (4 vCPU G/VT, us-east-1); g4dn.xlarge 0,526 $/sa doğrulandı; onaylı: 20 $ bütçe alarmı, 22:00 TR otomatik durdurma, Elastic IP; sunucu çalışıyor (54-158-92-136.sslip.io, health ok); webhook AWS'de; canlı test PR #5 (test/aws-canli, birleştirilmeyecek) 4/4 hata, ilk 362 sn (soğuk), ikinci 36 sn
- [Advisor feedback: ajanlar](advisor-feedback-agents.md) — 11 Ara danışman çoklu ajan istedi; dal feature/ip3-agent, inceleyici + doğrulayıcı, kural docs/ajan-deneyi.md; 11 Ara sonuç: kurala göre eklenmez (B1 F1 düştü), B3'te FP 31→12
- [Gemini dörtlü deney sonucu](gemini-free-quota-plan.md) — 14 Ara bitti 62/62; B2 bağlam 28/30 (gpt-oss 16), B3 RAG Gemini 0,56→0,80, gpt-oss değişmedi
- [Git Bash saat dilimi](git-bash-timezone.md) — TZ=Europe/Istanbul burada UTC verir; TR saati için düz date / Get-Date
