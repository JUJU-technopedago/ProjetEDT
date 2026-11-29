import { useEffect, useMemo, useState } from 'react'
import {
  Archive, Bell, ChevronDown, Github, LayoutGrid, ListFilter, Plus,
  Search, Settings, Sparkles, Users, X, Zap,
} from 'lucide-react'
import './App.css'

type Status = 'todo' | 'progress' | 'review' | 'done'
type Ticket = { id: string; title: string; description: string; status: Status; priority: 'High' | 'Medium' | 'Low'; tag: string; assignee: string; points: number }

const columns: { id: Status; title: string; color: string }[] = [
  { id: 'todo', title: 'À faire', color: '#78859a' },
  { id: 'progress', title: 'En cours', color: '#2f80ed' },
  { id: 'review', title: 'En revue', color: '#9b51e0' },
  { id: 'done', title: 'Terminé', color: '#27ae60' },
]

const initialTickets: Ticket[] = [
  { id: 'KAN-24', title: 'Créer le parcours d’onboarding', description: 'Guide interactif pour les nouveaux utilisateurs.', status: 'todo', priority: 'High', tag: 'Feature', assignee: 'AM', points: 8 },
  { id: 'KAN-25', title: 'Design system des notifications', description: 'Définir les variantes succès, erreur et information.', status: 'todo', priority: 'Medium', tag: 'Design', assignee: 'SK', points: 5 },
  { id: 'KAN-18', title: 'Synchroniser les utilisateurs', description: 'Importer les équipes depuis le workspace.', status: 'progress', priority: 'High', tag: 'Backend', assignee: 'JD', points: 8 },
  { id: 'KAN-21', title: 'Tableau des performances', description: 'Ajouter les métriques vélocité et cycle time.', status: 'progress', priority: 'Medium', tag: 'Feature', assignee: 'ML', points: 5 },
  { id: 'KAN-19', title: 'Améliorer l’accès mobile', description: 'Corriger la navigation sur petits écrans.', status: 'review', priority: 'Low', tag: 'Bug', assignee: 'AM', points: 3 },
  { id: 'KAN-16', title: 'Configurer les automatisations', description: 'Déclencher les actions selon le changement de statut.', status: 'done', priority: 'High', tag: 'Automation', assignee: 'JD', points: 5 },
]

function App() {
  const [tickets, setTickets] = useState<Ticket[]>(() => {
    const saved = localStorage.getItem('kanban-tickets')
    return saved ? JSON.parse(saved) : initialTickets
  })
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('Tous')
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [draft, setDraft] = useState({ title: '', description: '', priority: 'Medium' as Ticket['priority'], status: 'todo' as Status })

  useEffect(() => localStorage.setItem('kanban-tickets', JSON.stringify(tickets)), [tickets])

  const visibleTickets = useMemo(() => tickets.filter(ticket => {
    const matchesSearch = `${ticket.title} ${ticket.description} ${ticket.id}`.toLowerCase().includes(search.toLowerCase())
    const matchesFilter = filter === 'Tous' || ticket.priority === filter
    return matchesSearch && matchesFilter
  }), [tickets, search, filter])

  const addTicket = () => {
    if (!draft.title.trim()) return
    setTickets(current => [...current, {
      id: `KAN-${Date.now().toString().slice(-3)}`,
      title: draft.title.trim(), description: draft.description.trim() || 'Nouvelle tâche créée depuis BMAD.',
      status: draft.status, priority: draft.priority, tag: 'Feature', assignee: 'YOU', points: 3,
    }])
    setDraft({ title: '', description: '', priority: 'Medium', status: 'todo' })
    setIsModalOpen(false)
  }

  const moveTicket = (id: string, status: Status) => setTickets(current => current.map(ticket => ticket.id === id ? { ...ticket, status } : ticket))

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><span></span><span></span><span></span></div><strong>Kan<span>flow</span></strong></div>
        <nav>
          <button className="nav-item active"><LayoutGrid size={18}/><span>Backlog</span><b>12</b></button>
          <button className="nav-item"><Sparkles size={18}/><span>BMAD Stories</span></button>
          <button className="nav-item"><Archive size={18}/><span>Projets</span></button>
          <button className="nav-item"><Users size={18}/><span>Équipe</span></button>
        </nav>
        <div className="sidebar-bottom">
          <div className="github-card"><Github size={18}/><div><strong>GitHub</strong><small>main · synchronisé</small></div><span className="live-dot"></span></div>
          <button className="nav-item"><Settings size={18}/><span>Paramètres</span></button>
          <div className="profile"><div className="avatar">AU</div><div><strong>Alex User</strong><small>Product Owner</small></div><ChevronDown size={15}/></div>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">Workspace / Produit</p><h1>Tableau de sprint</h1></div>
          <div className="header-actions">
            <button className="icon-button" aria-label="Notifications"><Bell size={19}/></button>
            <button className="add-button" onClick={() => setIsModalOpen(true)}><Plus size={18}/> Nouveau ticket</button>
          </div>
        </header>

        <section className="toolbar">
          <div className="search"><Search size={17}/><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Rechercher une tâche…" /></div>
          <button className="filter-button"><ListFilter size={17}/> Filtres <ChevronDown size={14}/></button>
          <div className="priority-filter">
            {['Tous', 'High', 'Medium', 'Low'].map(item => <button key={item} className={filter === item ? 'selected' : ''} onClick={() => setFilter(item)}>{item === 'High' ? 'Élevée' : item === 'Medium' ? 'Moyenne' : item === 'Low' ? 'Faible' : item}</button>)}
          </div>
          <div className="sprint">Sprint 08 <span>·</span> 12 jours</div>
        </section>

        <section className="board">
          {columns.map(column => {
            const columnTickets = visibleTickets.filter(ticket => ticket.status === column.id)
            return (
              <div className="board-column" key={column.id}>
                <div className="column-header"><div><span className="status-dot" style={{ background: column.color }}></span><strong>{column.title}</strong><b>{columnTickets.length}</b></div><button onClick={() => { setDraft(current => ({ ...current, status: column.id })); setIsModalOpen(true) }}><Plus size={17}/></button></div>
                <div className="ticket-list">
                  {columnTickets.map(ticket => (
                    <article className="ticket" key={ticket.id} draggable onDragStart={event => event.dataTransfer.setData('ticket-id', ticket.id)} onDragOver={event => event.preventEvent?.()}>
                      <div className="ticket-meta"><span className={`tag ${ticket.tag.toLowerCase()}`}>{ticket.tag}</span><span className={`priority ${ticket.priority.toLowerCase()}`}>● {ticket.priority}</span></div>
                      <h3>{ticket.title}</h3>
                      <p>{ticket.description}</p>
                      <footer>
                        <div className="ticket-id">{ticket.id}</div>
                        <div className="footer-right"><span className="points">{ticket.points} pts</span><div className="avatar small">{ticket.assignee}</div></div>
                      </footer>
                      <select className="move-select" value={ticket.status} onChange={event => moveTicket(ticket.id, event.target.value as Status)} aria-label={`Déplacer ${ticket.title}`}>
                        {columns.map(option => <option value={option.id} key={option.id}>{option.title}</option>)}
                      </select>
                    </article>
                  ))}
                  {columnTickets.length === 0 && <button className="empty-column" onClick={() => { setDraft(current => ({ ...current, status: column.id })); setIsModalOpen(true) }}><Plus size={16}/> Ajouter une tâche</button>}
                </div>
                <div className="column-dropzone" onDragOver={event => event.preventDefault()} onDrop={event => { const id = event.dataTransfer.getData('ticket-id'); if (id) moveTicket(id, column.id) }}></div>
              </div>
            )
          })}
        </section>
      </main>

      {isModalOpen && <div className="modal-backdrop" onMouseDown={() => setIsModalOpen(false)}>
        <div className="modal" onMouseDown={event => event.stopPropagation()}>
          <div className="modal-header"><div><span className="modal-icon"><Zap size={18}/></span><div><p>Nouvelle story</p><h2>Créer un ticket</h2></div></div><button onClick={() => setIsModalOpen(false)}><X size={19}/></button></div>
          <label>Titre<input autoFocus value={draft.title} onChange={event => setDraft({ ...draft, title: event.target.value })} placeholder="Que faut-il accomplir ?" /></label>
          <label>Description<textarea value={draft.description} onChange={event => setDraft({ ...draft, description: event.target.value })} placeholder="Décrivez l’objectif et les critères d’acceptation…" /></label>
          <div className="modal-grid"><label>Priorité<select value={draft.priority} onChange={event => setDraft({ ...draft, priority: event.target.value as Ticket['priority'] })}><option>High</option><option>Medium</option><option>Low</option></select></label><label>Statut<select value={draft.status} onChange={event => setDraft({ ...draft, status: event.target.value as Status })}>{columns.map(column => <option value={column.id} key={column.id}>{column.title}</option>)}</select></label></div>
          <div className="modal-actions"><button className="cancel" onClick={() => setIsModalOpen(false)}>Annuler</button><button className="create" onClick={addTicket}>Créer le ticket</button></div>
        </div>
      </div>}
    </div>
  )
}

export default App
