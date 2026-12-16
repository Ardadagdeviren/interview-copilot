# GitHub Workflow

## Commit imzası (ZORUNLU KURAL)

**Commit'lere asla Claude imzası eklenmez.** Bu kural, commit'i bir insan ya da
bir AI aracı (Claude Code dahil) atsa da geçerlidir.

Commit mesajlarında ve PR açıklamalarında şunlar **yasaktır**:

- `Co-Authored-By: Claude ... <noreply@anthropic.com>` satırı
- `🤖 Generated with [Claude Code](https://claude.com/claude-code)` satırı
- Claude, Anthropic veya başka bir AI aracını yazar/ortak yazar olarak gösteren her türlü imza

Commit'in tek yazarı repo sahibidir (git `user.name` / `user.email`).
AI aracı kullanılıyorsa, aracın varsayılan imza ayarı bu kuralı geçersiz kılmaz.
