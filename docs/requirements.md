# YumaX — Tələblər, İstifadəçi Hekayələri və Ssenarilər

## 1. İstifadəçi Hekayələri (User Stories) və Qəbul Meyarları

### US-1: Avtoyumaların axtarışı və filtrasiyası
**Hekayə:** Sürücü olaraq yaxınlıqdakı avtoyumaları rayon, ünvan, açıq olma statusu, ən az növbə və ən yüksək reytinqə görə filtrləmək istəyirəm ki, vaxt itirmədən ən uyğun məkanı seçim.

**Qəbul meyarları:**
- Ana səhifədə rayon seçimi, ad/ünvan axtarışı, "Hazırda açıq olanlar" seçimi və sıralama ("Ən az növbə", "Ən yüksək reytinq", "Ən tez boşalma") mövcuddur.
- "Hazırda açıq olanlar" aktiv edildikdə `CLOSED` və `BUSY` statuslu məkanlar nəticədən çıxarılır.
- Hər kartda canlı növbə sayı, təxmini boşalma vaxtı, boş boks sayı və orta ulduz reytinqi görünür.

---

### US-2: Canlı boks (peron) sxemini görmək
**Hekayə:** Sürücü olaraq seçdiyim avtoyumanın hər bir boksunun real vəziyyətini rənglərlə görmək istəyirəm ki, boş və ya tez boşalan boksu seçə bilim.

**Qəbul meyarları:**
- Hər aktiv boks 3 aydın rəng nişanı ilə göstərilir: **Yaşıl** (`Boş`), **Qırmızı** (`Maşın yuyulur`), **Sarı** (`Rezerv edilib`).
- Məşğul və ya rezerv edilmiş boksun üzərində cari bilet kodu, dövlət nömrə nişanı və təxmini boşalma dəqiqəsi göstərilir.
- Boksun üzərinə kliklədikdə rezervasiya formunda avtomatik həmin boks seçilir.

---

### US-3: Birbaşa telefon və WhatsApp əlaqəsi
**Hekayə:** Sürücü olaraq əlavə sualım olduqda avtoyuma sahibi ilə bir toxunuşla zəng və ya WhatsApp vasitəsilə əlaqə saxlamaq istəyirəm.

**Qəbul meyarları:**
- Həm əsas siyahıda, həm avtoyuma səhifəsində, həm də bilet səhifəsində düzgün formatlanmış `tel:+994...` və `https://wa.me/994...` linkləri mövcuddur.
- Sahibkar profil səhifəsində nömrəni yenilədikdə əlaqə linkləri dərhal yenilənir.

---

### US-4: Maşın növünə görə avtomatik qiymət/müddət və növbə tutma
**Hekayə:** Sürücü olaraq maşın növünü (Sedan, SUV, Mikroavtobus) və xidməti seçdikdə qiymətin və yuma müddətinin avtomatik hesablanmasını və unikal bilet kodu (`YX-104`) almağı istəyirəm.

**Qəbul meyarları:**
- Xidmət seçildikdə dəqiq müddət və AZN qiyməti (məs: Sedan 25 dəq / 12 AZN, SUV 35 dəq / 18 AZN, Mikroavtobus 45 dəq / 25 AZN) formda dərhal əks olunur.
- Rezervasiya uğurlu olduqda unikal bilet kodu (`YX-...`) yaradılır və istifadəçi bilet səhifəsinə yönləndirilir.
- `CLOSED` statuslu avtoyumada növbə tutmaq bloklanır.

---

### US-5: İkiqat rezervasiyanın (double-booking) qarşısının alınması
**Hekayə:** Sistem administratoru olaraq eyni boks və eyni vaxt slotuna iki sürücünün paralel sorğu göndərməsi halında yalnız birinin təsdiqlənməsini istəyirəm ki, boksda qarışıqlıq yaranmasın.

**Qəbul meyarları:**
- Paralel sorğular DB yazma kilidi + `uq_active_bay_slot` partial unique index ilə qorunur.
- Eyni boksa vaxt intervalı üst-üstə düşən (overlap) sorğu `409 Conflict` xətası və aydın mesajla geri qaytarılır.

---

### US-6: Sahibkar panelindən canlı növbə, profil və bilet idarəsi
**Hekayə:** Avtoyuma sahibi olaraq məkan məlumatlarını, boks sayını, canlı yerində növbə sayını (`+ / -` və ya birbaşa rəqəmlə), təxmini boşalma vaxtını, iş statusunu (`Açıq / Sıx / Müvəqqəti bağlı`) və gələn biletlərin mərhələlərini idarə etmək istəyirəm.

**Qəbul meyarları:**
- `/owner` panelində `+1`, `-1`, birbaşa növbə sayı, boşalma dəqiqəsi və iş statusu düymələri dərhal bazanı yeniləyir.
- Bilet cədvəlində yalnız vəziyyət maşınının icazə verdiyi düymələr göstərilir (`WAITING -> WASHING / CANCELLED / NO_SHOW`, `WASHING -> COMPLETED / CANCELLED`).
- Məkan profilində boks sayı artırılıb-azaldıla bilir.

---

### US-7: 15 dəqiqəlik gecikmə (`NO_SHOW`) ilə boksun avtomatik boşaldılması
**Hekayə:** Avtoyuma sahibi olaraq rezervasiya saatından 15 dəqiqə gecikən müştərinin biletinin avtomatik `NO_SHOW` olmasını və boksun növbəti maşın üçün açılmasını istəyirəm.

**Qəbul meyarları:**
- Slot vaxtından 14 dəqiqə keçibsə bilet `WAITING` qalır.
- 15 dəqiqə və daha çox gecikmədə bilet `NO_SHOW` statusuna keçir, audit jurnalına yazılır və boks dərhal `FREE` (Yaşıl) vəziyyətə qayıdır.

---

### US-8: Yalnız tamamlanmış biletlərə təsdiqlənmiş rəy və `/health` monitorinqi
**Hekayə:** Sürücü olaraq yalnız real yuma tamamlandıqdan sonra 1–5 ulduzlu rəy yaza bilmək, komanda olaraq isə sistemin sağlamlığını `/health` endpoint-i və JSON loglarla izləmək istəyirik.

**Qəbul meyarları:**
- Yalnız `COMPLETED` statuslu bilet kodu ilə rəy göndərmək mümkündür; `WAITING`, `WASHING`, `CANCELLED` və `NO_SHOW` biletlər rədd edilir.
- Hər tamamlanmış biletə maksimum 1 rəy icazəlidir (`ticket_id` unique constraint).
- `GET /health` bazada `SELECT 1` icra edərək JSON cavab qaytarır.

---

## 2. Given–When–Then Ssenariləri (Əsas Biznes Qaydaları)

### Ssenari 1: İcazəli vəziyyət maşını axını (`WAITING -> WASHING -> COMPLETED`)
- **Given** Yasamal Avtoyuma Mərkəzində `YX-120` kodlu bilet `WAITING` statusundadır.
- **When** avtoyuma sahibi əvvəlcə `WASHING`, sonra isə `COMPLETED` statusuna keçid edir.
- **Then** biletin `started_at` və `completed_at` vaxtları qeydə alınır və son status `COMPLETED` olur.

### Ssenari 2: Qadağan olunmuş keçidin bloklanması (`COMPLETED -> WASHING`)
- **Given** `YX-103` kodlu bilet artıq `COMPLETED` (və ya `CANCELLED`) son statusundadır.
- **When** həmin bilet üçün `WASHING` statusuna keçid sorğusu göndərilir.
- **Then** sistem `InvalidTransitionError` (HTTP 400) qaytarır və biletin statusu dəyişmir.

### Ssenari 3: Paralel ikiqat rezervasiyanın bloklanması
- **Given** Boks 1 saat `18:00` üçün boşdur.
- **When** 8 sürücü eyni anda Boks 1 və saat `18:00` üçün rezervasiya sorğusu göndərir.
- **Then** yalnız 1 sorğu `201 Created` ilə unikal bilet kodu alır, digər 7 sorğu isə `409 Conflict` cavabı ilə rədd edilir.

### Ssenari 4: 15 dəqiqəlik gecikmədə `NO_SHOW` və boksun boşaldılması
- **Given** `YX-125` bileti Boks 2 üçün `12:00` saatına `WAITING` statusunda rezerv edilib.
- **When** saat `12:15` olur və sürücü hələ `WASHING` mərhələsinə başlamayıb.
- **Then** `process_no_shows` bileti avtomatik `NO_SHOW` edir, audit logu yazır və Boks 2 növbəti sürücünün rezervasiyası üçün dərhal `FREE` (Yaşıl) olur.

### Ssenari 5: Dinamik gözləmə vaxtının hesablanması
- **Given** 2 bokslu avtoyumada Boks 1-də Sedan (25 dəq) 10 dəqiqədir yuyulur (15 dəq qalıb) və arxasında 35 dəqiqəlik SUV gözləyir (cəmi 50 dəq); Boks 2-də isə 35 dəqiqəlik SUV 5 dəqiqədir yuyulur (30 dəq qalıb).
- **When** yeni sürücü avtoyumanın təxmini boşalma vaxtını sorğulayır.
- **Then** sistem ən tez boşalacaq boksu (Boks 2) hesablayaraq dinamik gözləmə müddətini **30 dəqiqə** qaytarır.

### Ssenari 6: Yalnız `COMPLETED` biletə 1 dəfə rəy icazəsi
- **Given** `YX-111` bileti `COMPLETED`, `YX-102` bileti isə `WAITING` statusundadır.
- **When** `YX-102` ilə rəy göndərilir -> sistem `400 Bad Request` ilə bloklayır.
- **When** `YX-111` ilə ilk dəfə 5 ulduzlu rəy göndərilir -> sistem `201 Created` ilə qəbul edir.
- **When** `YX-111` ilə ikinci dəfə rəy göndərilir -> sistem təkrar rəyi `400 Bad Request` ilə bloklayır.
