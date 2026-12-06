import { useStore } from '../store/store';

interface Step {
  label: string;
  description: string;
  screen: 'brand' | 'team' | 'templates' | 'integrations';
  done: boolean;
}

export function DashboardScreen() {
  const { brand, team, templates, integrations, setScreen } = useStore();

  const brandDone = !!(brand.company && brand.short && brand.prefix.length >= 2);
  const teamDone = team.length > 0;
  const legalTemplates = templates.filter((t) =>
    ['template-sow-fixed.docx', 'template-sow-tm.docx', 'template-change-order.docx'].includes(t.filename)
  );
  const legalReviewed = legalTemplates.every((t) => t.status !== 'not-reviewed');
  const anyIntegration = integrations.smartsheet.enabled || integrations.microsoft365.outlook || integrations.microsoft365.teams || integrations.readAi || integrations.lucid;

  const steps: Step[] = [
    { label: 'Brand & Identity', description: 'Set company name, prefix, color, and logo', screen: 'brand', done: brandDone },
    { label: 'Team', description: 'Add at least one team member', screen: 'team', done: teamDone },
    { label: 'Templates', description: 'Review and approve legal-gated templates', screen: 'templates', done: legalReviewed },
    { label: 'Integrations', description: 'Enable connectors your team uses', screen: 'integrations', done: anyIntegration },
  ];

  const completedCount = steps.filter((s) => s.done).length;
  const requiredDone = brandDone && teamDone && legalReviewed;
  const progress = Math.round((completedCount / steps.length) * 100);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          {brand.short ? `${brand.short} Admin` : 'Welcome to Atlas'}
        </h1>
        <p className="text-gray-500 mt-1">Configure your plugin, then export the bundle for your team.</p>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-gray-700">Setup progress</h2>
          <span className="text-sm font-semibold text-gray-500">{completedCount} of {steps.length}</span>
        </div>
        <div className="w-full bg-gray-100 rounded-full h-2.5">
          <div
            className="h-2.5 rounded-full transition-all duration-500 ease-out"
            style={{
              width: `${progress}%`,
              background: progress === 100 ? '#16a34a' : brand.brandColor || '#1F3864',
            }}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {steps.map((step, i) => (
          <button
            key={step.screen}
            onClick={() => setScreen(step.screen)}
            className="bg-white rounded-xl border border-gray-200 p-5 text-left hover:border-navy-300 hover:shadow-sm transition-all group"
          >
            <div className="flex items-start gap-4">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 text-sm font-bold ${
                step.done
                  ? 'bg-green-100 text-green-600'
                  : 'bg-gray-100 text-gray-400'
              }`}>
                {step.done ? (
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" strokeWidth={2.5} stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                  </svg>
                ) : (
                  i + 1
                )}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-gray-900 group-hover:text-navy-700">{step.label}</h3>
                  {i < 3 && !step.done && (
                    <span className="text-[10px] font-medium text-amber-600 bg-amber-50 px-1.5 py-0.5 rounded">Required</span>
                  )}
                </div>
                <p className="text-xs text-gray-400 mt-0.5">{step.description}</p>
              </div>
              <svg className="w-4 h-4 text-gray-300 group-hover:text-navy-400 mt-1 flex-shrink-0" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" />
              </svg>
            </div>
          </button>
        ))}
      </div>

      {requiredDone && (
        <div className="bg-green-50 border border-green-200 rounded-xl p-5 flex items-center gap-4">
          <div className="w-10 h-10 bg-green-100 rounded-full flex items-center justify-center flex-shrink-0">
            <svg className="w-5 h-5 text-green-600" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
            </svg>
          </div>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-green-800">Ready to export</h3>
            <p className="text-xs text-green-700 mt-0.5">All required sections are complete. Export your bundle to distribute to the team.</p>
          </div>
          <button
            onClick={() => setScreen('export')}
            className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 transition-colors flex-shrink-0"
          >
            Export bundle
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <div className="text-xs font-medium text-gray-400 uppercase tracking-wider">Team members</div>
          <div className="text-2xl font-bold text-gray-900 mt-1">{team.length}</div>
          <div className="text-xs text-gray-400 mt-0.5">
            {team.filter((m) => m.role === 'lead').length} lead, {team.filter((m) => m.role === 'consultant').length} consultant, {team.filter((m) => m.role === 'technical').length} technical
          </div>
        </div>
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <div className="text-xs font-medium text-gray-400 uppercase tracking-wider">Templates reviewed</div>
          <div className="text-2xl font-bold text-gray-900 mt-1">
            {templates.filter((t) => t.status !== 'not-reviewed').length}
            <span className="text-sm font-normal text-gray-400"> / {templates.length}</span>
          </div>
          <div className="text-xs text-gray-400 mt-0.5">
            {legalTemplates.filter((t) => t.status === 'not-reviewed').length} legal templates pending
          </div>
        </div>
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <div className="text-xs font-medium text-gray-400 uppercase tracking-wider">Active guardrails</div>
          <div className="text-2xl font-bold text-gray-900 mt-1">
            {(() => {
              const g = useStore.getState().guardrails;
              let count = 4; // always-on
              count += Object.values(g.guardTools).filter(Boolean).length;
              if (g.guardNetwork.enabled) count++;
              if (g.guardGit.enabled) count++;
              return count;
            })()}
          </div>
          <div className="text-xs text-gray-400 mt-0.5">4 always on + configurable</div>
        </div>
      </div>
    </div>
  );
}
