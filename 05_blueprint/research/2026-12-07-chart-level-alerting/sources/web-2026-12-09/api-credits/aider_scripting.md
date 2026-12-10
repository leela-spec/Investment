URL: https://aider.chat/docs/scripting.html (HTML stripped to text)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

.site-nav > ul.nav-list:first-child > li > a,
.site-nav > ul.nav-list:first-child > li > ul > li:not(:nth-child(4)) > a,
.site-nav > ul.nav-list:first-child > li > ul > li > ul > li > a {
  background-image: none;
}
.site-nav > ul.nav-list:not(:first-child) a,
.site-nav li.external a {
  background-image: none;
}
.site-nav > ul.nav-list:first-child > li:nth-child(8) > ul > li:nth-child(4) > a {
  font-weight: 600;
  text-decoration: none;
}.site-nav > ul.nav-list:first-child > li:nth-child(8) > button svg,
.site-nav > ul.nav-list:first-child > li:nth-child(8) > ul > li:nth-child(4) > button svg {
  transform: rotate(-90deg);
}.site-nav > ul.nav-list:first-child > li.nav-list-item:nth-child(8) > ul.nav-list,
.site-nav > ul.nav-list:first-child > li.nav-list-item:nth-child(8) > ul.nav-list > li.nav-list-item:nth-child(4) > ul.nav-list {
  display: block;
}
Scripting aider | aider
{"@context":"https://schema.org","@type":"WebPage","description":"You can script aider via the command line or python.","headline":"Scripting aider","url":"https://aider.chat/docs/scripting.html"}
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
    More info
    Scripting aider
     Scripting aider
You can script aider via the command line or python.
     Command line
Aider takes a --message argument, where you can give it a natural language instruction.
It will do that one thing, apply the edits to the files and then exit.
So you could do:
aider --message "make a script that prints hello" hello.js
Or you can write simple shell scripts to apply the same instruction to many files:
for FILE in *.py ; do
    aider --message "add descriptive docstrings to all the functions" $FILE
done
Use aider --help to see all the 
command line options,
but these are useful for scripting:
--stream, --no-stream
                      Enable/disable streaming responses (default: True) [env var:
                      AIDER_STREAM]
--message COMMAND, --msg COMMAND, -m COMMAND
                      Specify a single message to send GPT, process reply then exit
                      (disables chat mode) [env var: AIDER_MESSAGE]
--message-file MESSAGE_FILE, -f MESSAGE_FILE
                      Specify a file containing the message to send GPT, process reply,
                      then exit (disables chat mode) [env var: AIDER_MESSAGE_FILE]
--yes                 Always say yes to every confirmation [env var: AIDER_YES]
--auto-commits, --no-auto-commits
                      Enable/disable auto commit of GPT changes (default: True) [env var:
                      AIDER_AUTO_COMMITS]
--dirty-commits, --no-dirty-commits
                      Enable/disable commits when repo is found dirty (default: True) [env
                      var: AIDER_DIRTY_COMMITS]
--dry-run, --no-dry-run
                      Perform a dry run without modifying files (default: False) [env var:
                      AIDER_DRY_RUN]
--commit              Commit all pending changes with a suitable commit message, then exit
                      [env var: AIDER_COMMIT]
     Python
You can also script aider from python:
from aider.coders import Coder
from aider.models import Model
# This is a list of files to add to the chat
fnames = ["greeting.py"]
model = Model("gpt-4-turbo")
# Create a coder object
coder = Coder.create(main_model=model, fnames=fnames)
# This will execute one instruction on those files and then return
coder.run("make a script that prints hello world")
# Send another instruction
coder.run("make it say goodbye")
# You can run in-chat "/" commands too
coder.run("/tokens")
See the
Coder.create() and Coder.init() methods
for all the supported arguments.
It can also be helpful to set the equivalent of --yes by doing this:
from aider.io import InputOutput
io = InputOutput(yes=True)
# ...
coder = Coder.create(model=model, fnames=fnames, io=io)
The python scripting API is not officially supported or documented,
and could change in future releases without providing backwards compatibility.
