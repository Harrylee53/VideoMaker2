import React from 'react';
import { Link } from 'react-router-dom';
import { PLATFORM_TUTORIALS } from '../utils/platformTutorials';
import WorkflowSteps from '../components/WorkflowSteps';

const QUICK_START = [
  { title: 'Finish setup', text: 'Choose your results folder, Reddit source, voice, and background. Publishing accounts can wait.', to: '/setup', action: 'Open Setup' },
  { title: 'Create one test video', text: 'Use Single video first. Confirm the voice, captions, background, and NVIDIA render look right.', to: '/create', action: 'Create a test' },
  { title: 'Review the result', text: 'Play the generated video in Library before connecting any public account.', to: '/library', action: 'Open Library' },
  { title: 'Connect publishing accounts', text: 'Add named accounts for YouTube, TikTok, Instagram, or Facebook.', to: '/publish?tab=platforms', action: 'Connect platforms' },
  { title: 'Plan a week in Autopilot', text: 'Choose a 7, 14, or 28-video preset, confirm the dates, then start the campaign once.', to: '/create?mode=autopilot', action: 'Open Autopilot' },
];

const Help = () => (
  <div className="workflow-page help-page">
    <WorkflowSteps />
    <header className="workflow-header">
      <div><p className="eyebrow">Help</p><h1>Learn the complete workflow</h1><p>Follow this once, then use Autopilot to prepare weeks of content in one run.</p></div>
      <Link className="btn btn-primary" to="/create?mode=autopilot">Plan a week</Link>
    </header>

    <section className="card help-section" aria-labelledby="quick-start-heading">
      <div><h2 id="quick-start-heading">Quick-start tutorial</h2><p>Work through these steps in order. Nothing is published until you select a platform and queue it.</p></div>
      <ol className="help-steps">
        {QUICK_START.map((step, index) => (
          <li key={step.title}><span className="help-step-number">{index + 1}</span><div><h3>{step.title}</h3><p>{step.text}</p><Link to={step.to}>{step.action} →</Link></div></li>
        ))}
      </ol>
    </section>

    <section className="card help-section" aria-labelledby="autopilot-help-heading">
      <div><h2 id="autopilot-help-heading">Autopilot: plan weeks in one day</h2><p>The recommended first campaign is seven videos with one simultaneous render.</p></div>
      <div className="help-callout"><strong>Recommended safe first run</strong><span>7 videos · Daily · Automatic NVIDIA · Generate only</span></div>
      <ol>
        <li>Choose the <strong>1 week · 7 videos</strong> preset.</li>
        <li>Enter a Reddit community and check every planned date.</li>
        <li>Leave platforms off for a review-only batch, or select configured accounts for automatic scheduling.</li>
        <li>Keep simultaneous renders at 1 until a full campaign succeeds on your PC.</li>
        <li>Press <strong>Generate 7 videos</strong> once. Progress and the plan survive an app restart.</li>
      </ol>
      <Link className="btn btn-primary" to="/create?mode=autopilot">Start an Autopilot plan</Link>
    </section>

    <section className="help-section" aria-labelledby="platform-help-heading">
      <div><h2 id="platform-help-heading">Connect every publishing platform</h2><p>Open a guide below before entering credentials. Secret fields are write-only and are never displayed again.</p></div>
      <div className="help-platform-grid">
        {Object.entries(PLATFORM_TUTORIALS).map(([platform, tutorial]) => (
          <article className="card help-platform-card" key={platform}>
            <div className="help-platform-heading"><span aria-hidden="true">{tutorial.shortLabel || tutorial.title.slice(0, 2)}</span><div><h3>{tutorial.title}</h3><p>{tutorial.description}</p></div></div>
            <details><summary>What you need</summary><ul>{tutorial.requirements.map((requirement) => <li key={requirement}>{requirement}</li>)}</ul></details>
            <details><summary>Setup steps</summary><ol>{tutorial.steps.map((step) => <li key={step.title}><strong>{step.title}:</strong> {step.content}</li>)}</ol></details>
            {tutorial.prerequisites?.length > 0 && <p className="help-warning"><strong>Before starting:</strong> {tutorial.prerequisites.map((item) => item.message).join(', ')}</p>}
            <Link className="btn btn-secondary" to="/publish?tab=platforms">Open {tutorial.title} setup</Link>
          </article>
        ))}
      </div>
    </section>

    <section className="card help-section" aria-labelledby="nvidia-help-heading">
      <div><h2 id="nvidia-help-heading">NVIDIA rendering</h2><p>Autopilot’s “Automatic · prefer NVIDIA” setting selects NVENC when the app detects it.</p></div>
      <ul><li>Look for the green <strong>NVIDIA NVENC ready</strong> badge before starting a large batch.</li><li>Use one simultaneous render first; higher values increase CPU, memory, and disk pressure.</li><li>If NVIDIA is unavailable, update the NVIDIA driver and restart the app. CPU fallback remains available.</li></ul>
      <Link className="btn btn-secondary" to="/settings/system">Open system status</Link>
    </section>

    <section className="card help-section" aria-labelledby="publishing-safety-heading">
      <div><h2 id="publishing-safety-heading">Publishing safely</h2></div>
      <ul><li>Set each platform’s default visibility to private while testing.</li><li>Review titles, tags, dates, and selected accounts before starting upload workers.</li><li>A scheduled campaign persists across restarts. Use Publish → Queue to cancel or retry individual jobs.</li><li>Platform sessions and tokens can expire; reconnect an account when its readiness status changes.</li></ul>
      <div className="workflow-actions"><Link className="btn btn-secondary" to="/publish?tab=platforms">Platform setup</Link><Link className="btn btn-primary" to="/publish?tab=queue">Open publishing queue</Link></div>
    </section>
  </div>
);

export default Help;
