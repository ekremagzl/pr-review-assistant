---
name: track-work-packages
description: Proje belgesindeki iş paketi maddelerini her zaman takip et; danışman isteğiyle çakışınca kaymayı kullanıcıya açıkça söyle
metadata:
  type: feedback
---

Projenin resmi belgesinde iş paketleri (İP1–İP3...) ve her birinin maddeleri/çıktıları var. Kullanıcı bunu en başta verdi. İP2 maddeleri: tree-sitter ile fonksiyon düzeyinde parçalama; satır bazlı, tür ve önem dereceli yorum; depo indeksleme + RAG; hatalı/gereksiz yorumları eleyen doğrulama katmanı; test veri setinin tamamlanıp etiketlenmesi. Çıktılar: RAG'lı inceleme motoru, etiketli test veri seti.

2026-11-30'da kullanıcı, danışmanın istediği yerel model + ince ayara odaklanırken bu maddeleri takip etmediğim ve kaymayı söylemediğim için eleştirdi ("neden ona göre hareket etmiyorsun; tamam hocanın istedikleri daha önemli ama").

**Why:** Hocanın istekleri öncelikli, ama resmi plan da değerlendiriliyor. Kullanıcı hangi maddenin kaydığını kendisi fark etmek zorunda kaldı.
**How to apply:** Bir iş paketi üzerinde çalışırken planı belgedeki maddelerle karşılaştır. Bir madde zaman ya da öncelik yüzünden kayacaksa bunu baştan söyle ve kararı kullanıcıya bırak. "Nerede kaldık" cevabına iş paketi maddelerinin durumunu da ekle. Bkz. [[advisor-feedback-local-llm]], [[ip2-todo-2026-11-30]].
