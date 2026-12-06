import { useState } from 'react';
import { useStore } from '../store/store';
import type { TeamMember } from '../store/types';

function uid() { return Math.random().toString(36).slice(2, 10); }

const ROLE_LABELS: Record<TeamMember['role'], string> = { lead: 'Lead', consultant: 'Consultant', technical: 'Technical' };
const ROLE_COLORS: Record<TeamMember['role'], string> = { lead: 'bg-purple-100 text-purple-700', consultant: 'bg-blue-100 text-blue-700', technical: 'bg-amber-100 text-amber-700' };

export function TeamScreen() {
  const { team, addTeamMember, updateTeamMember, removeTeamMember } = useStore();
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState({ name: '', email: '', role: 'consultant' as TeamMember['role'], clients: '' });

  const save = () => {
    if (!draft.name.trim() || !draft.email.trim()) return;
    if (editing) {
      updateTeamMember(editing, { name: draft.name, email: draft.email, role: draft.role, clients: draft.clients.split(',').map(c => c.trim()).filter(Boolean) });
      setEditing(null);
    } else {
      addTeamMember({ id: uid(), name: draft.name, email: draft.email, role: draft.role, netsuiteAccess: draft.role !== 'consultant', clients: draft.clients.split(',').map(c => c.trim()).filter(Boolean), reportsTo: '' });
    }
    setDraft({ name: '', email: '', role: 'consultant', clients: '' });
  };

  const startEdit = (m: TeamMember) => {
    setEditing(m.id);
    setDraft({ name: m.name, email: m.email, role: m.role, clients: m.clients.join(', ') });
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Team</h1>
        <p className="text-gray-500 mt-1">Manage who can use Atlas and their access level.</p>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">
          {editing ? 'Edit member' : 'Add team member'}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
            <input
              type="text"
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
              placeholder="Jane Doe"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input
              type="email"
              value={draft.email}
              onChange={(e) => setDraft({ ...draft, email: e.target.value })}
              placeholder="jane@company.com"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Role</label>
            <select
              value={draft.role}
              onChange={(e) => setDraft({ ...draft, role: e.target.value as TeamMember['role'] })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none bg-white"
            >
              <option value="lead">Lead</option>
              <option value="consultant">Consultant</option>
              <option value="technical">Technical (Developer)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Clients</label>
            <input
              type="text"
              value={draft.clients}
              onChange={(e) => setDraft({ ...draft, clients: e.target.value })}
              placeholder="acme, globex"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
            />
          </div>
        </div>
        <div className="flex gap-2 mt-4">
          <button
            onClick={save}
            disabled={!draft.name.trim() || !draft.email.trim()}
            className="px-4 py-2 bg-navy-700 text-white rounded-lg text-sm font-medium hover:bg-navy-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {editing ? 'Update' : 'Add member'}
          </button>
          {editing && (
            <button
              onClick={() => { setEditing(null); setDraft({ name: '', email: '', role: 'consultant', clients: '' }); }}
              className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm font-medium hover:bg-gray-200 transition-colors"
            >
              Cancel
            </button>
          )}
        </div>
      </div>

      {team.length > 0 ? (
        <>
          {/* Desktop table */}
          <div className="hidden md:block bg-white rounded-xl border border-gray-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 text-left text-xs font-semibold text-gray-400 uppercase tracking-wider">
                  <th className="px-6 py-3">Name</th>
                  <th className="px-6 py-3">Email</th>
                  <th className="px-6 py-3">Role</th>
                  <th className="px-6 py-3">Clients</th>
                  <th className="px-6 py-3 w-24"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {team.map((m) => (
                  <tr key={m.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 font-medium text-gray-900">{m.name}</td>
                    <td className="px-6 py-4 text-gray-500">{m.email}</td>
                    <td className="px-6 py-4">
                      <span className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold ${ROLE_COLORS[m.role]}`}>
                        {ROLE_LABELS[m.role]}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-gray-500">{m.clients.join(', ') || '—'}</td>
                    <td className="px-6 py-4">
                      <div className="flex gap-2 justify-end">
                        <button onClick={() => startEdit(m)} className="text-gray-400 hover:text-navy-600">
                          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Zm0 0L19.5 7.125" />
                          </svg>
                        </button>
                        <button onClick={() => removeTeamMember(m.id)} className="text-gray-400 hover:text-red-600">
                          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                          </svg>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="md:hidden space-y-3">
            {team.map((m) => (
              <div key={m.id} className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="font-medium text-gray-900 text-sm">{m.name}</div>
                    <div className="text-xs text-gray-500 mt-0.5">{m.email}</div>
                  </div>
                  <span className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold ${ROLE_COLORS[m.role]}`}>
                    {ROLE_LABELS[m.role]}
                  </span>
                </div>
                {m.clients.length > 0 && (
                  <div className="text-xs text-gray-400 mt-2">Clients: {m.clients.join(', ')}</div>
                )}
                <div className="flex gap-3 mt-3 pt-3 border-t border-gray-100">
                  <button onClick={() => startEdit(m)} className="text-xs text-navy-600 font-medium">Edit</button>
                  <button onClick={() => removeTeamMember(m.id)} className="text-xs text-red-600 font-medium">Remove</button>
                </div>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <svg className="w-12 h-12 mx-auto text-gray-300 mb-4" fill="none" viewBox="0 0 24 24" strokeWidth={1} stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z" />
          </svg>
          <p className="text-gray-500">No team members yet. Add your first member above.</p>
        </div>
      )}
    </div>
  );
}
