"""RAG: repodaki ilgili kodu bulup inceleme promptuna ekler.

Akış:  chunker (kodu parçalara böl) → embedder (vektöre çevir) → store (sakla)
       retriever (her PR'da: diff'le ilgili parçaları getir) → review.build_review_prompt(diff, bağlam)
"""
