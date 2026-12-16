# Interview Copilot

## Arayüz kuralları

- **Metin hiçbir yerde "…" ile kesilmez.** Profil adı, ortak aday, mülakatçı gibi uzun metinler tam görünmeli: ya kutu büyür ya da metin alt satıra geçer. `text-overflow: ellipsis`, `-webkit-line-clamp` ve metni kırpan `white-space: nowrap` + `overflow: hidden` kullanma; yerine `overflow-wrap: anywhere` ve `min-width: 0` kullan. Yan yana duran seçim kutuları sığmazsa `flex-wrap: wrap` ile alt satıra geçer.
