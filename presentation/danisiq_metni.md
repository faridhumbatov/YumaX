# YumaX — Təqdimat Üçün Danışıq Mətni

Bu sənəd `YumaX_Teqdimat.pptx` təqdimatı zamanı slaydlar üzrə səlis və təbii çıxış etmək üçün hazırlanmışdır. Mətn 3 bərabər bölməyə ("1-ci Hissə", "2-ci Hissə", "3-cü Hissə") ayrılmışdır.

---

## 1-ci Hissə

### Slayd 1 — Giriş (YumaX)
Salam. Təqdim olunan layihə **YumaX** — Azərbaycandakı avtoyumalar üçün canlı boks vəziyyətini göstərən və onlayn növbə rezervasiyası aparan veb tətbiqidir. Təqdimat üç hissədən ibarətdir: əvvəlcə real həyat problemi və sürücü interfeysi, daha sonra modul monolit arxitekturası, əsas növbə alqoritmləri və sahibkar paneli, sonda isə təsdiqlənmiş rəylər, avtomatlaşdırılmış testlər və CI/CD boru kəməri təqdim olunacaq.

### Slayd 2 — Mövcud Problem və YumaX Həlli
Gündəlik həyatda sürücülər avtoyumaya getdikdə neçə maşının növbədə olduğunu və neçə dəqiqə gözləyəcəyini əvvəlcədən bilmir. Çox vaxt məkana çatdıqdan sonra uzun növbə səbəbindən vaxt itkisi yaranır. Digər tərəfdən, maşın növünə görə xidmət qiyməti və müddəti əvvəlcədən aydın olmur, telefonla şifahi yazılan növbələrdə isə iki maşın eyni saatda eyni boksa düşə bilir.

YumaX bu problemləri praktiki şəkildə həll edir: avtoyumaların canlı boks sxemi yaşıl, qırmızı və sarı rənglərlə göstərilir, maşın növünə görə qiymət və müddət avtomatik hesablanır, paralel sorğularda ikiqat rezervasiya bloklanır və yalnız tamamlanmış xidmətdən sonra rəy yazmağa icazə verilir.

### Slayd 3 — Sürücü İnterfeysi: Filtrləmə, Reytinq və Əlaqə
Ekrandakı real tətbiq görüntüsündə əsas avtoyuma siyahısı göstərilir. Sürücü məkanları rayon və ünvan üzrə axtara, yalnız hazırda açıq olanları seçə və nəticələri ən az növbə, ən yüksək reytinq və ya ən tez boşalma vaxtına görə sıralaya bilir.

Hər avtoyuma kartında canlı növbə sayı, təxmini boşalma vaxtı, boş boks sayı, təsdiqlənmiş ulduz reytinqi və rəngli boks zolağı əks olunur. Əlavə olaraq, hər məkanın kartında birbaşa zəng üçün `tel:` linki və WhatsApp yazışması üçün `wa.me/` düyməsi yerləşdirilib.

### Slayd 4 — Canlı Boks Sxemi və Avtomatik Qiymət Hesablanması
Avtoyuma səhifəsinə daxil olduqda canlı boks sxemi açılır: **yaşıl** boks boş olduğunu, **qırmızı** boks maşının hazırda yuyulduğunu, **sarı** boks isə rezerv edildiyini göstərir. Sürücü istənilən boksun üzərinə klikləyərək sağdakı rezervasiya formunda həmin boksu seçə bilir.

Maşın növü və xidmət seçildikdə — məsələn, Sedan 25 dəqiqə və 12 AZN, SUV 35 dəqiqə və 18 AZN, Mikroavtobus 45 dəqiqə və 25 AZN — sistem müddəti və xidmət haqqını dərhal hesablayır. Sürücü hazır 15 dəqiqəlik vaxt slotlarından birini seçib məlumatları təsdiqlədikdə unikal bilet kodu yaranır.

---

## 2-ci Hissə

### Slayd 5 — Modul Monolit Arxitekturası və Texnologiya Seçimi
İkinci hissədə sistemin texniki quruluşu və əsas biznes məntiqi təqdim olunur. Layihədə mikroservis əvəzinə **Modul Monolit** arxitekturası seçilmişdir. Kod `app/modules/` qovluğu altında aydın sərhədlərə malik üç müstəqil modula bölünür: `carwashes`, `queue` və `reviews_audit`. Modullar bir-birinin daxili cədvəllərinə birbaşa müdaxilə etmir; bütün əlaqə açıq `interface.py` qatı vasitəsilə qurulur.

Texnologiya yığını kimi Python üzərində **FastAPI**, **SQLAlchemy**, **Alembic** miqrasiyaları, **SQLite** (WAL rejimi) və **Jinja2** seçilmişdir. Bu yanaşma həm atomar verilənlər bazası tranzaksiyalarını sadə saxlayır, həm də gələcəkdə `DATABASE_URL` dəyişməklə PostgreSQL-ə keçid imkanı yaradır.

### Slayd 6 — Queue Modulu: Atomar Rezervasiya və Vəziyyət Maşını
Layihənin əsas çətin hissəsi `queue` moduludur. Hər bir növbə bileti ciddi vəziyyət maşını (**State Machine**) ilə idarə olunur. İcazəli keçidlər yalnız bunlardır: `WAITING` vəziyyətindən `WASHING`, `CANCELLED` və ya `NO_SHOW` vəziyyətinə; `WASHING` vəziyyətindən isə `COMPLETED` və ya `CANCELLED` vəziyyətinə. `COMPLETED`, `CANCELLED` və `NO_SHOW` son vəziyyətlərdir — məsələn, tamamlanmış və ya ləğv olunmuş biletin yenidən `WASHING` statusuna keçirilməsi kod səviyyəsində sərt şəkildə bloklanır.

Paralel ikiqat rezervasiyanın qarşısı dörd qatlı qoruma ilə alınır: rezervasiya anında boks sətri üzərində SQLite yazma kilidi götürülür, proses kilidi sorğuları ardıcıllaşdırır, vaxt intervallarının üst-üstə düşməsi yoxlanılır və nəhayət verilənlər bazasında `uq_active_bay_slot` adlı partial unique index eyni boks və slot üçün aktiv dublikatı texniki olaraq imkansız edir.

### Slayd 7 — 15 Dəq NO_SHOW, Dinamik Gözləmə və Bilet Səhifəsi
Digər vacib biznes qaydası **15 dəqiqəlik NO_SHOW** mexanizmidir. Əgər sürücü rezerv etdiyi saatdan 15 dəqiqə gecikərsə və hələ yuma başlamayıbsa, sistem bileti avtomatik `NO_SHOW` edir, hadisəni audit jurnalına yazır və boksu dərhal növbəti maşın üçün boşaldır.

Dinamik gözləmə vaxtı isə təxmini sabit rəqəm deyil: sistem hazırda yuyulan maşınların qalan dəqiqələrini, gözləyən biletlərin xidmət müddətlərini və sahibkarın əlavə etdiyi yerində növbəni aktiv bokslar üzrə paylayaraq ən tez boşalacaq boksun dəqiqəsini hesablayır. Sağdakı skrinşotda yeni yaradılmış `YX-112` bilet səhifəsi və tamamlanmadan rəy yazmağın bağlı olduğu görünür.

### Slayd 8 — Avtoyuma Sahibinin İdarə Paneli (`/owner`)
Sahibkar paneli real iş şəraitində sürətli istifadə üçün sadə və aydın qurulub. Avtoyuma sahibi burada yerində gələn maşınlar üçün canlı növbə sayını `+1` və `-1` düymələri ilə və ya birbaşa rəqəm yazmaqla yeniləyə, boşalma vaxtını idarə edə və iş statusunu **Açıq**, **Sıx** və ya **Müvəqqəti bağlı** rejiminə keçirə bilir.

Aşağıdakı bilet cədvəlində hər bilet üçün yalnız vəziyyət maşınının icazə verdiyi düymələr göstərilir: gözləyən maşın üçün "Yumanı başlat", "Gəlmədi" və ya "Ləğv et", yuyulan maşın üçün isə "Tamamla" və "Ləğv et". Bundan başqa, sahibkar məkan profilini, əlaqə nömrəsini və aktiv boks sayını eyni səhifədən redaktə edə bilir.

---

## 3-cü Hissə

### Slayd 9 — Təsdiqlənmiş Rəylər, JSON Loglama və `/health`
Üçüncü hissədə sistemin etibarlılığı, müşahidə oluna bilməsi və keyfiyyət yoxlaması təqdim olunur. `reviews_audit` modulunda saxta reytinqlərin qarşısını almaq üçün iki sərt qayda işləyir: birincisi, 1–5 ulduzlu rəy yalnız `COMPLETED` statuslu real bilet kodu ilə göndərilə bilər; ikincisi, `ticket_id` üzərindəki unikal məhdudiyyət sayəsində bir tamamlanmış biletə yalnız bir rəy yazmaq mümkündür.

Sistemdə bütün HTTP sorğuları və əsas biznes hadisələri (`ticket_created`, `ticket_transitioned`, `no_show_auto_released`, `review_created`) strukturlu JSON formatında loglanır. Ekranda göstərilən `GET /health` endpoint-i isə verilənlər bazasında `SELECT 1` sorğusunu icra edərək tətbiqin və bazanın sağlamlıq vəziyyətini JSON formatında qaytarır.

### Slayd 10 — Avtomatlaşdırılmış Testlər və Örtük Hesabatı
Tətbiqin bütün əsas qaydaları `pytest` ilə avtomatlaşdırılmış unit və inteqrasiya testləri ilə təsdiqlənmişdir. Ekrandakı real test çıxışında göründüyü kimi, cəmi **35 testin hamısı uğurla keçir** və ümumi kod örtüyü **89 faiz**, əsas `queue/service.py` faylında isə **95 faiz** təşkil edir.

Test paketi icazəli və qadağan olunmuş bütün vəziyyət maşını keçidlərini, 8 paralel axınla eyni boksa ikiqat rezervasiya hücumunun bloklanmasını, 14-cü və 15-ci dəqiqə `NO_SHOW` davranışını, dinamik gözləmə hesablamasını, yalnız `COMPLETED` biletə rəy icazəsini və səhv/boş girişlərin idarəsini əhatə edir.

### Slayd 11 — Docker, GitHub Actions CI və Təhlükəsizlik
Layihə tam konteynerləşdirilib: tək `docker compose up --build` komandası imici yığır, Alembic miqrasiyasını icra edir, nümunə Azərbaycan avtoyumalarını bazaya əlavə edir və tətbiqi işə salır. Konteyner təhlükəsizlik məqsədilə root olmayan istifadəçi ilə işləyir və daxili `HEALTHCHECK` mexanizminə malikdir.

GitHub Actions CI boru kəməri hər push və Pull Request zamanı `ruff` lint və formatlama yoxlamasını, `pytest` və coverage hesabatını, `Semgrep` statik təhlükəsizlik skanını, eləcə də Docker imicinin `Trivy` zəiflik skanını avtomatik icra edir. Əlavə olaraq, `main` budağında birbaşa push qadağandır — dəyişikliklər yalnız ən azı bir təsdiq və yaşıl CI nəticəsi ilə birləşdirilir.

### Slayd 12 — Yekun Nəticələr və Gələcək İnkişaf İmkanları
Yekun olaraq, YumaX üç aydın modula bölünmüş, tam işlək, yüksək test örtüyünə və sənədləşdirilmiş arxitektura qərarlarına (ADR və C4 diaqramları) malik real həyat tətbiqidir.

Gələcək mərhələlərdə sistemin yüksək yüklü istifadəsi üçün `DATABASE_URL` vasitəsilə PostgreSQL-ə keçid, növbə yaxınlaşdıqda sürücülərə avtomatik SMS və ya WhatsApp bildirişi göndərilməsi, həmçinin GPS əsaslı xəritə məsafə filtri və sahibkarlar üçün ayrıca giriş autentifikasiyası əlavə edilə bilər. Diqqət üçün təşəkkür edilir.
