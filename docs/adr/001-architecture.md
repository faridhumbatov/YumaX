# ADR 001: Mikroservis əvəzinə Modul Monolit Arxitekturasının Seçilməsi

- **Status:** Qəbul edilib
- **Tarix:** 2026-12-23
- **Müəlliflər:** Fərid, Rəsul, Hikmət

## Kontekst

YumaX 3 nəfərlik tələbə komandası tərəfindən bir semestr ərzində hazırlanan real həyat tətbiqidir. Sistemdə üç əsas domen var: avtoyuma/boks profilləri (`carwashes`), canlı növbə və atomar rezervasiya (`queue`), eləcə də təsdiqlənmiş rəylər və audit (`reviews_audit`).

Bu mərhələdə iki əsas arxitektura variantı müzakirə olundu:
1. Hər domen üçün ayrıca mikroservis + HTTP/mesaj növbəsi + ayrıca verilənlər bazası.
2. Tək yerləşdirilən tətbiq daxilində aydın sərhədlərə və açıq `interface.py` qatına malik **Modul Monolit**.

## Qərar

**Modul Monolit** arxitekturası seçildi. Kod `app/modules/` altında üç müstəqil paketə bölünür:
- `app/modules/carwashes`
- `app/modules/queue`
- `app/modules/reviews_audit`

Modullar bir-birinin daxili cədvəl və köməkçi funksiyalarına birbaşa daxil olmur; əlaqə yalnız hər modulun açıq `interface.py` faylı vasitəsilə qurulur.

## Əsaslandırma

1. **Atomar DB tranzaksiyaları:** Eyni boksda ikiqat rezervasiyanın qarşısını almaq üçün `bays` üzərində yazma kilidi və `queue_tickets` cədvəlinə yazma eyni lokal ACID tranzaksiyada icra olunur. Mikroservislərdə bunun üçün paylanmış kilid (Redis/Redlock) və ya Saga mexanizmi lazım olardı.
2. **3 nəfərlik komanda üçün uyğun mürəkkəblik:** Tək repozitoriya, tək `Dockerfile` və tək `docker compose up --build` komandası həm inkişafı, həm testləri, həm də müdafiə zamanı canlı demonu sadələşdirir.
3. **Gələcəkdə bölünmə imkanı:** Modullar arası asılılıq biristiqamətli və `interface.py` ilə məhdudlaşdığı üçün gələcəkdə istənilən modul (məsələn, `reviews_audit`) minimal dəyişikliklə ayrı servisə çıxarıla bilər.

## Nəticələr (Müsbət və Mənfi Tərəflər)

- **Müsbət:** Sürətli inkişaf, yüksək test örtüyü, aşağı gecikmə (şəbəkə çağırışı yoxdur), asan sazlama (debugging).
- **Mənfi / Risk:** Bütün modullar eyni prosesdə işlədiyi üçün fərqli modulları ayrı-ayrılıqda miqyaslandırmaq mümkün deyil; intizamı qorumaq üçün PR yoxlamalarında modul sərhədlərinə diqqət yetirilməlidir.
