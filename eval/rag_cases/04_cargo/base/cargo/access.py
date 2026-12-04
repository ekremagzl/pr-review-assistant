def scoped_filters(user):
    """Gönderi sorgularına eklenmesi ZORUNLU süzgeç: kullanıcı yalnızca kendi şirketinin gönderilerini görür.

    Dönen sözlükteki company_id hiçbir koşulda istekten gelen bir değerle değiştirilmemelidir.
    """
    return {"company_id": user["company_id"]}
