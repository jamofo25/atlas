import { useStore } from '../store/store';

function Toggle({ label, description, checked, onChange, locked }: { label: string; description: string; checked: boolean; onChange: (v: boolean) => void; locked?: boolean }) {
  return (
    <div className="flex items-center justify-between py-3">
      <div>
        <div className="text-sm font-medium text-gray-900">{label}</div>
        <div className="text-xs text-gray-400">{description}</div>
      </div>
      <button
        onClick={() => !locked && onChange(!checked)}
        className={`relative w-11 h-6 rounded-full transition-colors ${locked ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'} ${checked ? 'bg-navy-600' : 'bg-gray-300'}`}
      >
        <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${checked ? 'translate-x-5' : ''}`} />
      </button>
    </div>
  );
}

export function GuardrailsScreen() {
  const { guardrails, setGuardrails } = useStore();

  const updateToolGuard = (key: keyof typeof guardrails.guardTools, value: boolean) => {
    setGuardrails({ guardTools: { ...guardrails.guardTools, [key]: value } });
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Guardrails</h1>
        <p className="text-gray-500 mt-1">Configure the safety hooks that protect your team from accidental actions.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Tool Guard</h2>
            <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-medium">Active</span>
          </div>
          <p className="text-xs text-gray-400 mb-4">Blocks or prompts before sensitive connector actions.</p>
          <div className="divide-y divide-gray-100">
            <Toggle label="Email sending" description="Block sending email without approval" checked={guardrails.guardTools.emailSend} onChange={(v) => updateToolGuard('emailSend', v)} />
            <Toggle label="Calendar writes" description="Block creating/editing calendar events" checked={guardrails.guardTools.calendarWrite} onChange={(v) => updateToolGuard('calendarWrite', v)} />
            <Toggle label="Smartsheet writes" description="Require approval for Smartsheet changes" checked={guardrails.guardTools.smartsheetWrite} onChange={(v) => updateToolGuard('smartsheetWrite', v)} />
            <Toggle label="Teams posting" description="Block sending Teams messages" checked={guardrails.guardTools.teamsPost} onChange={(v) => updateToolGuard('teamsPost', v)} />
            <Toggle label="NetSuite deletes" description="Block deleting NetSuite records" checked={guardrails.guardTools.nsDelete} onChange={(v) => updateToolGuard('nsDelete', v)} />
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Network Guard</h2>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${guardrails.guardNetwork.enabled ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-600'}`}>
              {guardrails.guardNetwork.enabled ? 'Active' : 'Disabled'}
            </span>
          </div>
          <p className="text-xs text-gray-400 mb-4">Blocks outbound data to hosts outside the allowlist.</p>
          <Toggle label="Enable network guard" description="Ask before sending data to unknown hosts" checked={guardrails.guardNetwork.enabled} onChange={(v) => setGuardrails({ guardNetwork: { ...guardrails.guardNetwork, enabled: v } })} />
          {guardrails.guardNetwork.enabled && (
            <div className="mt-3 pt-3 border-t border-gray-100">
              <label className="block text-xs font-medium text-gray-500 mb-1">Allowed hosts (one per line)</label>
              <textarea
                value={guardrails.guardNetwork.allowedHosts.join('\n')}
                onChange={(e) => setGuardrails({ guardNetwork: { ...guardrails.guardNetwork, allowedHosts: e.target.value.split('\n').map(h => h.trim()).filter(Boolean) } })}
                placeholder="api.example.com"
                rows={3}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
              />
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Git Guard</h2>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${guardrails.guardGit.enabled ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-600'}`}>
              {guardrails.guardGit.enabled ? 'Active' : 'Disabled'}
            </span>
          </div>
          <p className="text-xs text-gray-400 mb-4">Controls push behavior and branch protection.</p>
          <div className="divide-y divide-gray-100">
            <Toggle label="Enable git guard" description="Block pushes to non-origin remotes" checked={guardrails.guardGit.enabled} onChange={(v) => setGuardrails({ guardGit: { ...guardrails.guardGit, enabled: v } })} />
            <Toggle label="Allow force push" description="Permit git push --force" checked={guardrails.guardGit.forcePush} onChange={(v) => setGuardrails({ guardGit: { ...guardrails.guardGit, forcePush: v } })} />
          </div>
          {guardrails.guardGit.enabled && (
            <div className="mt-3 pt-3 border-t border-gray-100">
              <label className="block text-xs font-medium text-gray-500 mb-1">Protected branches</label>
              <input
                type="text"
                value={guardrails.guardGit.protectedBranches.join(', ')}
                onChange={(e) => setGuardrails({ guardGit: { ...guardrails.guardGit, protectedBranches: e.target.value.split(',').map(b => b.trim()).filter(Boolean) } })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
              />
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-1">Always on</h2>
          <p className="text-xs text-gray-400 mb-4">These guards cannot be disabled.</p>
          <div className="divide-y divide-gray-100">
            <Toggle label="Auth guard" description="Verifies identity against signed-in account" checked={true} onChange={() => {}} locked />
            <Toggle label="Workspace guard" description="Protects workspace paths from unintended writes" checked={true} onChange={() => {}} locked />
            <Toggle label="Client guard" description="Protects client files from unintended writes" checked={true} onChange={() => {}} locked />
            <Toggle label="Audit log" description="Records connector writes and deploys" checked={true} onChange={() => {}} locked />
          </div>
        </div>
      </div>
    </div>
  );
}
