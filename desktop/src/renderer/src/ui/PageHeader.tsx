import type { ReactNode } from 'react'

type PageHeaderProps = {
  title: string
  description?: string
  /** Başlığın sağında duran düğmeler. */
  actions?: ReactNode
}

/** Ana penceredeki her sayfanın üstündeki ortak başlık. */
export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <header className="page-header">
      <div className="page-header__text">
        <h1>{title}</h1>
        {description && <p className="page-header__description">{description}</p>}
      </div>
      {actions && <div className="page-header__actions">{actions}</div>}
    </header>
  )
}
