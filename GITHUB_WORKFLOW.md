# GitHub Workflow

Bu projede commit, branch ve pull request kuralları.

## Commit imzası (ZORUNLU KURAL)

**Commit'lere asla Claude imzası eklenmez.** Bu kural, commit'i bir insan ya da
bir AI aracı (Claude Code dahil) atsa da geçerlidir.

Commit mesajlarında ve PR açıklamalarında şunlar **yasaktır**:

- `Co-Authored-By: Claude ... <noreply@anthropic.com>` satırı
- `🤖 Generated with [Claude Code](https://claude.com/claude-code)` satırı
- Claude, Anthropic veya başka bir AI aracını yazar/ortak yazar olarak gösteren her türlü imza

Commit'in tek yazarı repo sahibidir (git `user.name` / `user.email`).
AI aracı kullanılıyorsa, aracın varsayılan imza ayarı bu kuralı geçersiz kılmaz.

## Commit mesajı formatı

[Conventional Commits](https://www.conventionalcommits.org/) kullanılır:

```
<type>: <kısa açıklama>

<isteğe bağlı gövde: neyin neden değiştiği>
```

Türler: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `ci`

- Başlık satırı kısa ve emir kipinde olsun (ör. `fix: handle lost audio source`).
- Gövde, değişikliğin *neden* yapıldığını anlatsın; birden fazla değişiklik varsa `-` ile listelensin.
- Gövdenin sonuna imza satırı **eklenmez**.

## Branch akışı

- `main` her zaman çalışır durumda tutulur.
- Yeni iş için `main`'den branch açılır: `feat/<konu>`, `fix/<konu>`, `refactor/<konu>`, `docs/<konu>`.
- İlk push `-u` ile yapılır: `git push -u origin <branch>`.

## Pull request

1. Branch'teki tüm commit'leri gözden geçir: `git diff main...HEAD`.
2. PR açıklaması şunları içersin:
   - **Özet:** ne değişti ve neden
   - **Test planı:** nasıl doğrulandı / doğrulanacak (yapılacaklar listesi)
3. PR açıklamasına da AI imzası eklenmez (yukarıdaki kural).
4. Merge'den önce testler geçmeli ve çakışmalar çözülmüş olmalı.

## Commit öncesi kontrol

- [ ] `.env` veya gizli anahtar içeren dosya commit'lenmiyor (`.env.example` dışında)
- [ ] Testler geçiyor
- [ ] Commit mesajı formatlı ve **Claude imzası içermiyor**
