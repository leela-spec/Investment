URL: https://aider.chat/docs/install.html (HTML stripped to text)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

.site-nav > ul.nav-list:first-child > li:not(:nth-child(1)) > a,
.site-nav > ul.nav-list:first-child > li > ul > li > a,
.site-nav > ul.nav-list:first-child > li > ul > li > ul > li > a {
  background-image: none;
}
.site-nav > ul.nav-list:not(:first-child) a,
.site-nav li.external a {
  background-image: none;
}
.site-nav > ul.nav-list:first-child > li:nth-child(1) > a {
  font-weight: 600;
  text-decoration: none;
}.site-nav > ul.nav-list:first-child > li:nth-child(1) > button svg {
  transform: rotate(-90deg);
}.site-nav > ul.nav-list:first-child > li.nav-list-item:nth-child(1) > ul.nav-list {
  display: block;
}
Installation | aider
{"@context":"https://schema.org","@type":"WebPage","description":"How to install and get started pair programming with aider.","headline":"Installation","url":"https://aider.chat/docs/install.html"}
  @font-face {
    font-family: GlassTTYVT220;
    src: local("Glass TTY VT220"), local("Glass TTY VT220 Medium"), url(/assets/Glass_TTY_VT220.ttf) format("truetype");
  }
  .site-title {
    font-size: 1.8rem;
    font-weight: 700;
    font-family: 'GlassTTYVT220', monospace;
    color: #14b014; /* terminal green color */
    text-decoration: none;
    letter-spacing: 0.5px;
  }
  /* For SVG logo inside site-title */
  .site-title img {
    height: 1.8rem;
    vertical-align: middle;
  }
  /* Sidebar gradient styling to match hero section */
  .side-bar { 
    background: linear-gradient(135deg, #ffffff 0%, rgba(20, 176, 20, 0.01) 25%, rgba(20, 176, 20, 0.04) 40%, rgba(220, 230, 255, 0.4) 60%, rgba(205, 218, 255, 0.4) 80%, #F5F6FA 100%);
  }
  @media (max-width: 50em) {
    .ea-ad--sidebar { display: none; }
    .ea-ad--mobile { display: block; }
  }
  document.addEventListener('DOMContentLoaded', function() {
    const siteTitle = document.querySelector('.site-title');
    if (siteTitle) {
      const textContent = siteTitle.textContent; // Save the text for fallback
      // Create new image element
      const logoImg = new Image();
      logoImg.src = '/assets/logo.svg';
      logoImg.alt = 'Aider Logo';
      logoImg.style.height = '1.8rem';
      logoImg.style.verticalAlign = 'middle';
      // Only replace if image loads successfully
      logoImg.onload = function() {
        siteTitle.textContent = ''; // Clear text
        siteTitle.appendChild(logoImg);
      };
      // If image fails to load, do nothing (keep the text)
      logoImg.onerror = function() {
        console.log('SVG logo failed to load, keeping text fallback');
      };
    }
  });
  Skip to main content
  Link
  Menu
  Expand
  (external link)
  Document
  Search
  Copy
  Copied
  aider
    InstallationOptional stepsAider with dockerGitHub CodespacesReplit
    UsageTipsIn-chat commandsChat modesTutorial videosVoice-to-code with aiderImages &amp; web pagesPrompt cachingAider in your IDENotificationsAider in your browserSpecifying coding conventionsCopy/paste with web chatLinting and testingEditing config &amp; text files
    Connecting to LLMsOpenAIAnthropicGeminiGROQLM StudioxAIAzureCohereDeepSeekOllamaOpenAI compatible APIsOpenRouterGitHub CopilotVertex AIAmazon BedrockOther LLMsModel warnings
    ConfigurationAPI KeysOptions referenceYAML config fileConfig with .envEditor configurationReasoning modelsAdvanced model settingsModel Aliases
    TroubleshootingFile editing problemsModel warningsToken limitsAider not foundDependency versionsModels and API keysUsing /help
    Screen recordingsAdd language support via tree-sitter-language-packAdd –auto-accept-architect featureDon’t /drop read-only files added at launchWarn when users apply unsupported reasoning settings
    Example chat transcriptsCreate a simple flask app with aiderModify an open source 2048 game with aiderA complex multi-file change, with debuggingCreate a “black box” test caseAutomatically update docs with aiderBuild pong with aider and pygame.Complete a css exercise with aiderDownload, analyze and plot US Census dataEditing an asciinema cast file with aiderHello aider!Honor the NO_COLOR environment variableImprove css styling of chat transcriptsSemantic search &amp; replace code with aider
    More infoGit integrationSupported languagesRepository mapScripting aiderInfinite outputEdit formatsAnalyticsPrivacy policyFAQRelease history
    Aider LLM LeaderboardsCode editing leaderboardRefactoring leaderboardScores by release dateBenchmark notesContributing resultsAider blog
          <a href="https://github.com/Aider-AI/aider" class="nav-list-link external"
          >
            GitHub
          <a href="https://discord.gg/Y7X7bhMQFV" class="nav-list-link external"
          >
            Discord
    Aider is AI pair programming in your terminal.
    Aider is on
    GitHub
    and
    Discord.
        <a href="https://github.com/Aider-AI/aider" class="site-button"
        >
          GitHub
        <a href="https://discord.gg/Y7X7bhMQFV" class="site-button"
        >
          Discord
        <a href="/blog/" class="site-button"
        >
          Blog
     Installation
     Get started quickly with aider-install
If you already have python 3.8-3.13 installed, you can get started quickly like this.
First, install aider:
python -m pip install aider-install
aider-install
Start working with aider on your codebase:
# Change directory into your codebase
cd /to/your/project
# DeepSeek
aider --model deepseek --api-key deepseek=&lt;key&gt;
# Claude 3.7 Sonnet
aider --model sonnet --api-key anthropic=&lt;key&gt;
# o3-mini
aider --model o3-mini --api-key openai=&lt;key&gt;
This will install aider in its own separate python environment.
If needed, 
aider-install will also install a separate version of python 3.12 to use with aider.
Once aider is installed,
there are also some optional install steps.
See the usage instructions to start coding with aider.
     One-liners
These one-liners will install aider, along with python 3.12 if needed.
They are based on the 
uv installers.
     Mac &amp; Linux
Use curl to download the script and execute it with sh:
curl -LsSf https://aider.chat/install.sh | sh
If your system doesn’t have curl, you can use wget:
wget -qO- https://aider.chat/install.sh | sh
     Windows
powershell -ExecutionPolicy ByPass -c "irm https://aider.chat/install.ps1 | iex"
     Install with uv
You can install aider with uv:
python -m pip install uv  # If you need to install uv
uv tool install --force --python python3.12 --with pip aider-chat@latest
This will install uv using your existing python version 3.8-3.13,
and use it to install aider.
If needed, 
uv will automatically install a separate python 3.12 to use with aider.
Also see the
docs on other methods for installing uv itself.
     Install with pipx
You can install aider with pipx:
python -m pip install pipx  # If you need to install pipx
pipx install aider-chat
You can use pipx to install aider with python versions 3.9-3.12.
Also see the
docs on other methods for installing pipx itself.
     Other install methods
You can install aider with the methods described below, but one of the above
methods is usually safer.
     Install with pip
If you install with pip, you should consider
using a 
virtual environment
to keep aider’s dependencies separated.
You can use pip to install aider with python versions 3.9-3.12.
python -m pip install -U --upgrade-strategy only-if-needed aider-chat
In some environments you may get “aider command not found” errors.
You can try python -m aider or 
see here for more info.
     Installing with package managers
It’s best to install aider using one of methods
recommended above.
While aider is available in a number of system package managers,
they often install aider with incorrect dependencies.
     Next steps…
There are some optional install steps you could consider.
See the usage instructions to start coding with aider.
Table of contents
    Optional steps
    Aider with docker
    GitHub Codespaces
    Replit
