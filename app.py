import os
import json
import logging
from flask import Flask, jsonify, request, render_template_string
from src.pipeline import run_pipeline
from src.extractors.github_extractor import fetch_github_data

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("WebUI")

app = Flask(__name__)

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

def get_sample_data():
    ats_path = os.path.join(PROJECT_ROOT, "sample_data", "ats_sample.json")
    if os.path.exists(ats_path):
        with open(ats_path, "r", encoding="utf-8") as f:
            return f.read()
    return "{}"

def get_default_config():
    config_path = os.path.join(PROJECT_ROOT, "config", "default_config.json")
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return f.read()
    return "{}"

def get_custom_config():
    config_path = os.path.join(PROJECT_ROOT, "config", "custom_config.json")
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return f.read()
    return "{}"

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Eightfold.ai Candidate Transformer Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #f8fafc;
            --card-bg: #ffffff;
            --border-color: #e2e8f0;
            --accent-primary: #1d4ed8;       /* Eightfold Brand Blue */
            --accent-secondary: #0f172a;     /* Deep Navy */
            --accent-hover: #1e40af;
            --text-main: #0f172a;
            --text-secondary: #475569;
            --success: #059669;
            --warning: #d97706;
            --shadow-sm: 0 1px 3px 0 rgba(0, 0, 0, 0.05), 0 1px 2px 0 rgba(0, 0, 0, 0.03);
            --shadow-md: 0 4px 12px -2px rgba(15, 23, 42, 0.06), 0 2px 6px -1px rgba(15, 23, 42, 0.03);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Inter', sans-serif;
            background-color: var(--bg-base);
            color: var(--text-main);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            background-image: 
                radial-gradient(circle at 10% 20%, rgba(29, 78, 216, 0.015) 0%, transparent 40%),
                radial-gradient(circle at 90% 80%, rgba(15, 23, 42, 0.015) 0%, transparent 40%);
        }

        header {
            padding: 16px 40px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid var(--border-color);
            background: #ffffff;
            position: sticky;
            top: 0;
            z-index: 10;
            box-shadow: var(--shadow-sm);
        }

        .logo-section {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .logo-text {
            font-size: 1.2rem;
            font-weight: 800;
            letter-spacing: -0.5px;
            color: var(--accent-secondary);
        }

        .logo-text span {
            color: var(--accent-primary);
        }

        .badge {
            background: rgba(29, 78, 216, 0.06);
            color: var(--accent-primary);
            border: 1px solid rgba(29, 78, 216, 0.15);
            padding: 4px 12px;
            border-radius: 99px;
            font-size: 0.75rem;
            font-weight: 600;
        }

        main {
            flex: 1;
            display: grid;
            grid-template-columns: 1fr 1.2fr;
            gap: 28px;
            padding: 32px 40px;
            max-width: 1600px;
            margin: 0 auto;
            width: 100%;
        }

        .panel {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 24px;
            display: flex;
            flex-direction: column;
            gap: 20px;
            box-shadow: var(--shadow-md);
        }

        h2 {
            font-size: 1.05rem;
            font-weight: 700;
            color: var(--accent-secondary);
            display: flex;
            align-items: center;
            gap: 8px;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 12px;
        }

        .form-group {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        label {
            font-size: 0.8rem;
            font-weight: 600;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        select, textarea {
            width: 100%;
            background: #f8fafc;
            border: 1px solid var(--border-color);
            border-radius: 8px;
            color: var(--text-main);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            padding: 12px;
            transition: all 0.2s ease;
        }

        select:focus, textarea:focus {
            outline: none;
            border-color: var(--accent-primary);
            box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.1);
        }

        select {
            cursor: pointer;
            font-family: inherit;
            font-weight: 500;
        }

        textarea {
            resize: vertical;
            min-height: 220px;
        }

        .btn-run {
            background: var(--accent-primary);
            color: white;
            border: none;
            padding: 14px;
            border-radius: 8px;
            font-size: 0.9rem;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.15s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }

        .btn-run:hover {
            background: var(--accent-hover);
        }

        .btn-run:active {
            transform: scale(0.98);
        }

        .output-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 12px;
        }

        .output-header h2 {
            border-bottom: none;
            padding-bottom: 0;
        }

        .tabs {
            display: flex;
            background: #f1f5f9;
            padding: 3px;
            border-radius: 8px;
            border: 1px solid var(--border-color);
        }

        .tab-btn {
            background: none;
            border: none;
            color: var(--text-secondary);
            padding: 6px 14px;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s ease;
        }

        .tab-btn.active {
            background: #ffffff;
            color: var(--accent-primary);
            box-shadow: var(--shadow-sm);
        }

        .tab-content {
            display: none;
            flex: 1;
        }

        .tab-content.active {
            display: flex;
            flex-direction: column;
        }

        pre {
            background: #0f172a;
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 16px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            overflow: auto;
            flex: 1;
            color: #38bdf8;
            max-height: 520px;
        }

        .dashboard {
            display: grid;
            grid-template-columns: 80px 1fr;
            gap: 20px;
            align-items: center;
            padding: 16px;
            background: #f8fafc;
            border: 1px solid var(--border-color);
            border-radius: 10px;
        }

        .gauge-container {
            position: relative;
            width: 72px;
            height: 72px;
        }

        .gauge-svg {
            transform: rotate(-90deg);
        }

        .gauge-bg {
            fill: none;
            stroke: #e2e8f0;
            stroke-width: 6;
        }

        .gauge-fill {
            fill: none;
            stroke: var(--accent-primary);
            stroke-width: 6;
            stroke-dasharray: 201;
            stroke-dashoffset: 201;
            transition: stroke-dashoffset 0.8s ease-out;
            stroke-linecap: round;
        }

        .gauge-text {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 0.85rem;
            font-weight: 800;
            color: var(--accent-secondary);
        }

        .dashboard-meta {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .dashboard-meta h3 {
            font-size: 1rem;
            font-weight: 700;
            color: var(--accent-secondary);
        }

        .dashboard-meta p {
            font-size: 0.8rem;
            color: var(--text-secondary);
        }

        .profile-container {
            display: flex;
            flex-direction: column;
            gap: 16px;
            overflow-y: auto;
            max-height: 520px;
            padding-right: 4px;
        }

        .profile-card {
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 12px;
            background: #ffffff;
            box-shadow: var(--shadow-sm);
        }

        .profile-card h4 {
            font-size: 0.8rem;
            color: var(--accent-primary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            font-weight: 700;
            border-left: 3px solid var(--accent-primary);
            padding-left: 8px;
        }

        .profile-name {
            font-size: 1.3rem;
            font-weight: 800;
            color: var(--accent-secondary);
        }

        .profile-info {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            font-size: 0.75rem;
            color: var(--text-secondary);
        }

        .info-item {
            background: #f1f5f9;
            padding: 4px 10px;
            border-radius: 6px;
            border: 1px solid var(--border-color);
            font-weight: 500;
        }

        .skills-grid {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }

        .skill-tag {
            background: #f1f5f9;
            border: 1px solid var(--border-color);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 6px;
            color: var(--text-main);
        }

        .skill-tag.high {
            border-color: rgba(5, 150, 105, 0.3);
            background: rgba(5, 150, 105, 0.05);
            color: var(--success);
        }

        .skill-dot {
            width: 5px;
            height: 5px;
            border-radius: 50%;
            background: var(--text-secondary);
        }

        .skill-tag.high .skill-dot {
            background: var(--success);
        }

        .timeline {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        .timeline-item {
            border-left: 2px solid #e2e8f0;
            padding-left: 14px;
            margin-left: 6px;
            position: relative;
        }

        .timeline-item::before {
            content: '';
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--accent-primary);
            position: absolute;
            left: -5px;
            top: 4px;
        }

        .timeline-title {
            font-size: 0.8rem;
            font-weight: 700;
            color: var(--accent-secondary);
        }

        .timeline-subtitle {
            font-size: 0.75rem;
            color: var(--text-secondary);
            font-weight: 500;
        }

        .timeline-desc {
            font-size: 0.75rem;
            margin-top: 4px;
            line-height: 1.35;
            color: var(--text-secondary);
        }

        table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.75rem;
        }

        th, td {
            text-align: left;
            padding: 8px 12px;
            border-bottom: 1px solid var(--border-color);
        }

        th {
            font-weight: 700;
            color: var(--text-secondary);
            background: #f8fafc;
        }

        td {
            color: var(--text-main);
        }

        .source-tag {
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 0.65rem;
            font-weight: 700;
        }

        .source-tag.ats {
            background: rgba(29, 78, 216, 0.08);
            color: var(--accent-primary);
            border: 1px solid rgba(29, 78, 216, 0.15);
        }

        .source-tag.github {
            background: rgba(15, 23, 42, 0.08);
            color: var(--accent-secondary);
            border: 1px solid rgba(15, 23, 42, 0.15);
        }

        .source-tag.both {
            background: rgba(5, 150, 105, 0.08);
            color: var(--success);
            border: 1px solid rgba(5, 150, 105, 0.15);
        }

        .defense-card {
            border-top: 3px solid var(--accent-primary);
            background: #eff6ff;
            padding: 16px;
            border-radius: 8px;
            font-size: 0.8rem;
            line-height: 1.45;
            color: #1e3a8a;
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .defense-card h4 {
            font-weight: 700;
            color: var(--accent-primary);
        }
    </style>
</head>
<body>
    <header>
        <div class="logo-section">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M12 2L2 7L12 12L22 7L12 2Z" fill="var(--accent-primary)"/>
                <path d="M2 17L12 22L22 17" stroke="var(--accent-primary)" stroke-width="2" stroke-linecap="round"/>
                <path d="M2 12L12 17L22 12" stroke="var(--accent-primary)" stroke-width="2" stroke-linecap="round"/>
            </svg>
            <div class="logo-text">eightfold<span>.ai</span></div>
            <span class="badge">Candidate Transformer</span>
        </div>
    </header>

    <main>
        <!-- INPUT PANEL -->
        <div class="panel">
            <h2>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                Ingested Sources & Configs
            </h2>

            <div class="form-group">
                <label for="ats-input">Structured Ingestion (ATS JSON)</label>
                <textarea id="ats-input">{{ ats_json }}</textarea>
            </div>

            <div class="form-group">
                <label for="config-select">Projection Custom Preset</label>
                <select id="config-select" onchange="loadConfigPreset(this.value)">
                    <option value="default">Default Configuration (All Fields + Confidence Metadata)</option>
                    <option value="custom">Remapped Configuration (Remapped Name, Flattened Skills, Omitted Metadata)</option>
                </select>
            </div>

            <div class="form-group">
                <label for="config-input">Projection Rules (JSON Config)</label>
                <textarea id="config-input" style="min-height: 120px;">{{ default_config }}</textarea>
            </div>

            <button class="btn-run" onclick="transformCandidate()">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>
                Transform & Project Profile
            </button>
        </div>

        <!-- OUTPUT PANEL -->
        <div class="panel">
            <div class="output-header">
                <h2>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><line x1="9" y1="3" x2="9" y2="21"></line></svg>
                    Transformed Profile Output
                </h2>

                <div class="tabs">
                    <button class="tab-btn active" onclick="switchTab(this, 'tab-preview')">Interactive Profile</button>
                    <button class="tab-btn" onclick="switchTab(this, 'tab-json')">Transformed JSON</button>
                    <button class="tab-btn" onclick="switchTab(this, 'tab-provenance')">Provenance logs</button>
                </div>
            </div>

            <!-- Dashboard Header -->
            <div class="dashboard" id="dashboard-meta-view">
                <div class="gauge-container">
                    <svg class="gauge-svg" width="72" height="72" viewBox="0 0 80 80">
                        <circle class="gauge-bg" cx="40" cy="40" r="32"/>
                        <circle class="gauge-fill" id="gauge-score" cx="40" cy="40" r="32"/>
                    </svg>
                    <div class="gauge-text" id="gauge-text">0%</div>
                </div>
                <div class="dashboard-meta">
                    <h3 id="resolved-candidate-name">Transformer Ready</h3>
                    <p id="resolved-candidate-id">Execute transformation to run merging & entity resolution checks.</p>
                </div>
            </div>

            <!-- Tab: Interactive Profile -->
            <div id="tab-preview" class="tab-content active">
                <div class="profile-container" id="profile-container-view">
                    <div class="profile-card">
                        <p style="color: var(--text-secondary); text-align: center;">Click "Transform & Project Profile" to run the transformer.</p>
                    </div>
                </div>
            </div>

            <!-- Tab: JSON Block -->
            <div id="tab-json" class="tab-content">
                <pre id="json-block">{ "status": "idle" }</pre>
            </div>

            <!-- Tab: Provenance -->
            <div id="tab-provenance" class="tab-content">
                <div class="profile-container" style="overflow-x: auto;">
                    <table>
                        <thead>
                            <tr>
                                <th>Field</th>
                                <th>Source Name</th>
                                <th>Transformation Method</th>
                            </tr>
                        </thead>
                        <tbody id="provenance-table-body">
                            <tr>
                                <td colspan="3" style="text-align: center; color: var(--text-secondary);">No active execution logs.</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </main>

    <script>
        const configs = {
            default: {{ default_config_raw | tojson }},
            custom: {{ custom_config_raw | tojson }}
        };

        function loadConfigPreset(preset) {
            document.getElementById('config-input').value = JSON.stringify(configs[preset], null, 2);
        }

        function switchTab(btnElement, tabId) {
            document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
            
            btnElement.classList.add('active');
            document.getElementById(tabId).classList.add('active');
        }

        function setGaugeValue(val) {
            const circle = document.getElementById('gauge-score');
            const text = document.getElementById('gauge-text');
            const circumference = 2 * Math.PI * 32;
            
            const offset = circumference - (val * circumference);
            circle.style.strokeDashoffset = offset;
            text.innerText = Math.round(val * 100) + '%';
        }

        function transformCandidate() {
            const atsJson = document.getElementById('ats-input').value;
            const configJson = document.getElementById('config-input').value;

            let parsedAts, parsedConfig;
            try {
                parsedAts = JSON.parse(atsJson);
            } catch (e) {
                alert('Invalid ATS JSON syntax!');
                return;
            }

            try {
                parsedConfig = JSON.parse(configJson);
            } catch (e) {
                alert('Invalid Config JSON syntax!');
                return;
            }

            fetch('/api/transform', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ats: parsedAts, config: parsedConfig })
            })
            .then(res => res.json())
            .then(data => {
                if (data.error) {
                    alert('Error: ' + data.error);
                    return;
                }
                
                // Display JSON
                document.getElementById('json-block').innerText = JSON.stringify(data.projected, null, 2);

                // Update gauge
                const confidence = data.projected.overall_confidence !== undefined ? data.projected.overall_confidence : 1.0;
                setGaugeValue(confidence);

                // Update name & ID
                const name = data.projected.full_name || data.projected.name || parsedAts.personal_info.name;
                const candidateId = data.projected.candidate_id || parsedAts.id;
                document.getElementById('resolved-candidate-name').innerText = name;
                document.getElementById('resolved-candidate-id').innerText = 'ID: ' + candidateId + ' | Resolved successfully';

                // Render Profile Details
                renderProfileView(data.projected);

                // Render Provenance Table
                renderProvenance(data.projected.provenance);
            })
            .catch(err => {
                console.error(err);
                alert('Connection failure or error running transformer.');
            });
        }

        function renderProfileView(profile) {
            const container = document.getElementById('profile-container-view');
            container.innerHTML = '';

            // Name card
            const nameCard = document.createElement('div');
            nameCard.className = 'profile-card';
            nameCard.innerHTML = `
                <h4>Personal Information</h4>
                <div class="profile-name">${profile.full_name || profile.name || 'Not Mapped'}</div>
                <div class="profile-info">
                    <span class="info-item">✉️ ${profile.emails ? profile.emails.join(', ') : (profile.primary_email || 'No email')}</span>
                    <span class="info-item">📞 ${profile.phones ? profile.phones.join(', ') : (profile.primary_phone || 'No phone')}</span>
                    <span class="info-item">📍 ${profile.location ? (profile.location.city + ', ' + profile.location.country) : 'Location Omitted'}</span>
                </div>
            `;
            container.appendChild(nameCard);

            // Experience card
            if (profile.experience && profile.experience.length > 0) {
                const expCard = document.createElement('div');
                expCard.className = 'profile-card';
                let expHTML = '<h4>Work Experience</h4><div class="timeline">';
                profile.experience.forEach(exp => {
                    expHTML += `
                        <div class="timeline-item">
                            <div class="timeline-title">${exp.title} — ${exp.company}</div>
                            <div class="timeline-subtitle">📅 ${exp.start} to ${exp.end || 'Present'}</div>
                            <div class="timeline-desc">${exp.summary || ''}</div>
                        </div>
                    `;
                });
                expHTML += '</div>';
                expCard.innerHTML = expHTML;
                container.appendChild(expCard);
            }

            // Education Card
            if (profile.education && profile.education.length > 0) {
                const eduCard = document.createElement('div');
                eduCard.className = 'profile-card';
                let eduHTML = '<h4>Education History</h4><div class="timeline">';
                profile.education.forEach(edu => {
                    eduHTML += `
                        <div class="timeline-item">
                            <div class="timeline-title">${edu.degree} in ${edu.field}</div>
                            <div class="timeline-subtitle">🏫 ${edu.institution} | Graduation Year: ${edu.end_year}</div>
                        </div>
                    `;
                });
                eduHTML += '</div>';
                eduCard.innerHTML = eduHTML;
                container.appendChild(eduCard);
            }

            // Skills Card
            const skills = profile.skills || profile.skills_list;
            if (skills && skills.length > 0) {
                const skillsCard = document.createElement('div');
                skillsCard.className = 'profile-card';
                let skillsHTML = '<h4>Technical Skills</h4><div class="skills-grid">';
                skills.forEach(skill => {
                    if (typeof skill === 'object') {
                        const isHigh = skill.confidence >= 1.0;
                        skillsHTML += `
                            <div class="skill-tag ${isHigh ? 'high' : ''}">
                                <div class="skill-dot"></div>
                                ${skill.name} (${Math.round(skill.confidence * 100)}%)
                            </div>
                        `;
                    } else {
                        skillsHTML += `
                            <div class="skill-tag">
                                <div class="skill-dot"></div>
                                ${skill}
                            </div>
                        `;
                    }
                });
                skillsHTML += '</div>';
                skillsCard.innerHTML = skillsHTML;
                container.appendChild(skillsCard);
            }
        }

        function renderProvenance(provenance) {
            const tbody = document.getElementById('provenance-table-body');
            tbody.innerHTML = '';

            if (!provenance || provenance.length === 0) {
                tbody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: var(--text-secondary);">No provenance metadata resolved in output config.</td></tr>';
                return;
            }

            provenance.forEach(prov => {
                const tr = document.createElement('tr');
                const srcLower = prov.source.toLowerCase();
                let classLabel = 'ats';
                if (srcLower.includes('&') || srcLower.includes('both')) {
                    classLabel = 'both';
                } else if (srcLower.includes('github')) {
                    classLabel = 'github';
                }
                
                tr.innerHTML = `
                    <td style="font-weight: 600;">${prov.field}</td>
                    <td><span class="source-tag ${classLabel}">${prov.source}</span></td>
                    <td>${prov.method}</td>
                `;
                tbody.appendChild(tr);
            });
        }
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(
        HTML_TEMPLATE,
        ats_json=get_sample_data(),
        default_config=get_default_config(),
        custom_config=get_default_config(),
        default_config_raw=json.loads(get_default_config()),
        custom_config_raw=json.loads(get_custom_config())
    )

@app.route("/api/transform", methods=["POST"])
def transform():
    data = request.get_json() or {}
    ats_data = data.get("ats")
    config = data.get("config")

    if not ats_data or not config:
        return jsonify({"error": "Missing ATS data or Config parameters"}), 400

    try:
        # Resolve GitHub URL
        personal_info = ats_data.get("personal_info", {})
        github_url = personal_info.get("github")
        if not github_url:
            social_links = personal_info.get("social_links", [])
            for link in social_links:
                if "github.com" in link:
                    github_url = link
                    break

        github_structured_data = {}
        if github_url:
            github_structured_data = fetch_github_data(github_url)

        # Write intermediate mock files inside github_sample_data for consistency
        github_sample_dir = os.path.join(PROJECT_ROOT, "github_sample_data")
        os.makedirs(github_sample_dir, exist_ok=True)

        github_sample_file = os.path.join(github_sample_dir, "github_sample.json")
        with open(github_sample_file, "w", encoding="utf-8") as f:
            json.dump(github_structured_data, f, indent=2)

        # Temp save ATS JSON as a file to match run_pipeline API parameter type
        temp_ats_file = os.path.join(PROJECT_ROOT, "sample_data", "ats_sample.json")
        with open(temp_ats_file, "w", encoding="utf-8") as f:
            json.dump(ats_data, f, indent=2)

        # Execute Pipeline
        projected = run_pipeline(
            ats_input=temp_ats_file,
            github_input=github_sample_file,
            config=config
        )

        return jsonify({"projected": projected})

    except Exception as e:
        logger.error(f"Error in transformation API: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
