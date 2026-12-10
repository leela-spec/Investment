URL: https://goose-docs.ai/docs/guides/goose-cli-commands (HTML stripped)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

 CLI Commands | goose | Your open source AI agent                     
     Skip to main content                    Quickstart  oi-kit  Blog  Docs  Tutorials    Discord      GitHub                                         Quickstart       Getting Started         oi-kit       Guides          Managing Sessions          Context Engineering          Recipes          Managing Tools         Updating goose      CLI Commands      CLI Providers      ACP Providers      Configuration Files      Set up goose in Zed      Environment Variables      Quick Tips      Tool Shim       Security          MCP Apps         MCP Elicitation      MCP Roots      Custom Distributions      LLM Rate Limits      Logging System      Usage Data      File Management      Run Tasks      Extension Link Allowlist      Remote Server      Offline Docs      Roaming Agents      Multi-Model Config      Codebase Analysis      Azure AI Foundry      Customizing the Sidebar      VMware Tanzu Platform      VMware Tanzu Platform - CLI Testing Guide      Terminal Integration         Tutorials          MCP Servers          Architecture Overview          Experimental          Troubleshooting                              Guides     CLI Commands      On this page     CLI Commands           Copy page              goose provides a command-line interface (CLI) with commands for managing sessions, configurations and extensions. This guide covers the main CLI commands and interactive session features. 
 Flag Naming Conventions ​  
 goose CLI follows consistent patterns for flag naming to make commands intuitive and predictable: 
   --session-id  : Used for session identifiers (e.g.,  20251108_1 ) 
   --schedule-id  : Used for schedule job identifiers (e.g.,  daily-report ) 
   -n, --name  : Used for human-readable names 
   --path  : Used for file paths (legacy support) 
   -o, --output  : Used for output file paths 
   -r, --resume  or  -r, --regex  : Context-dependent (resume for sessions, regex for filters) 
   -v, --verbose  : Used for verbose output 
   -l, --limit  : Used for limiting result counts 
   -f, --format  : Used for specifying output formats 
   -w, --working_dir  : Used for working directory filters 
 Core Commands ​  
 help ​  
 Display the help menu. 
  Usage:  
      goose --help       
 configure ​  
 Configure goose settings - providers, extensions, etc. 
  Usage:  
      goose configure       
        Type to Filter   When selecting from menus in  goose configure , start typing to filter options in real-time. This works for lists of providers, extensions, and tools.   
 info [options] ​  
 Shows goose information, including the version, configuration file location, session storage, and logs. 
  Options:  
   -v, --verbose  : Show detailed configuration settings, including environment variables and enabled extensions 
  Usage:  
      goose info       
 version ​  
 Check the current goose version you have installed. 
  Usage:  
      goose --version       
 update [options] ​  
 Update the goose CLI to a newer version. 
  Options:  
   --canary, -c  : Update to the canary (development) version instead of the stable version 
   --reconfigure, -r  : Forces goose to reset configuration settings during the update process 
  Usage:  
      # Update to latest stable version     goose update          # Update to latest canary version     goose update --canary          # Update and reconfigure settings     goose update --reconfigure       
 completion ​  
 Generate shell-specific scripts to enable tab completion of goose commands, subcommands, and options. The script is printed to stdout, so you need to redirect it to the appropriate location for your shell and then reload or source your shell configuration. 
 Once installed, you can: 
 Press Tab to see available commands and subcommands 
 Complete command names and flags automatically 
 Discover options without checking  --help  
  Arguments:  
   &lt;SHELL&gt;  : The shell to generate completions for. Supported shells:  bash ,  elvish ,  fish ,  nu ,  powershell ,  zsh  
  Usage:  
      # Generate completion script for your shell (outputs to stdout)     goose completion bash     goose completion zsh     goose completion fish     goose completion nu       
  Installation by Shell:  
   Zsh  Bash  Fish  Nushell  PowerShell     Add this line to your  ~/.zshrc :       eval &quot;$(goose completion zsh)&quot;        Then reload your shell:       source ~/.zshrc          Add this line to your  ~/.bashrc  or  ~/.bash_profile :       eval &quot;$(goose completion bash)&quot;        Then reload your shell:       source ~/.bashrc               goose completion fish &gt; ~/.config/fish/completions/goose.fish        Then restart your terminal or run  exec fish .         let autoload_dir = ($nu.user-autoload-dirs | first)     mkdir $autoload_dir     goose completion nu | save --force ($autoload_dir | path join &quot;goose.nu&quot;)        Then restart Nushell or run:       source (($nu.user-autoload-dirs | first) | path join &quot;goose.nu&quot;)          Add this line to your PowerShell profile:       goose completion powershell | Out-String | Invoke-Expression        Then reload your profile:       . $PROFILE          
        Testing   After installing and reloading your shell, test completion by typing  goose   and pressing Tab to see available commands, or  goose session --  and Tab to see available options.   
 Session Management ​  
        Session Storage Migration   Starting with version 1.10.0, goose uses a SQLite database ( sessions.db ) instead of individual  .jsonl  files.
Your existing sessions are automatically imported to the database. Legacy  .jsonl  files remain on disk but are no longer managed by goose.   
 session [options] ​  
 Start or resume interactive chat sessions. 
  Basic Options:  
   --session-id &lt;session_id&gt;  : Specify a session by its ID (e.g., &#x27;20251108_1&#x27;) 
   -n, --name &lt;name&gt;  : Give the session a name 
   --path &lt;path&gt;  : Legacy parameter for specifying session by file path 
   -r, --resume  : Resume a previous session 
   --edit  : Open the session&#x27;s conversation in your editor ( $VISUAL  /  $EDITOR  /  vi ) as YAML. Edit, trim, or rewrite messages, then save and close to continue the session with the edited conversation. Must be used with  --resume . Can be combined with  --fork  to create a new session from the edited result. 
   --fork  : Create a new duplicate session with copied history. Must be used with  --resume . Provide  --name  or  --session-id  to fork a specific session. Otherwise, forks the most recent session. 
   --history  : Show previous messages when resuming a session 
   --container &lt;container_id&gt;  : Run extensions inside a  Docker container . 
   --debug  : Enable debug mode to output complete tool responses, detailed parameter values, and full file paths 
   --max-tool-repetitions &lt;NUMBER&gt;  : Set the maximum number of times the same tool can be called consecutively with identical parameters. Helps prevent infinite loops. 
   --max-turns &lt;NUMBER&gt;  : Set the maximum number of turns allowed without user input (default: 1000) 
  Extension Options:  
   --with-extension &lt;command&gt;  : Add stdio extensions. Format:  [name:]ENV1=val1 command args... . Without the optional  name: , the extension is named after the command — which is the launcher, not the server, for anything started through one ( npx ,  python -m ... ,  uvx ). That name prefixes every tool the server exposes ( npx__search ), and extensions started by the same launcher would otherwise collide, so goose names colliding ones after their full command line instead. Give an explicit name to control it:  --with-extension &quot;memory:npx -y @modelcontextprotocol/server-memory&quot;  exposes  memory__search . 
   --with-streamable-http-extension &lt;url&gt;  : Add remote extensions over Streamable HTTP 
   --with-builtin &lt;id&gt;  : Enable built-in extensions (e.g., &#x27;developer&#x27;, &#x27;computercontroller&#x27;) 
  Usage:  
      # Start a basic session     goose session -n my-project          # Resume a previous session     goose session --resume -n my-project     goose session --resume --session-id 20251108_2     goose session --resume --path ./session.json    # exported session     goose session --resume --path ./session.jsonl   # legacy session storage          # Fork a specific session by name     goose session --resume --fork --name my-project          # Fork the most recent session and show message history     goose session --resume --fork --history          # Edit a session&#x27;s conversation in your editor     goose session --resume --session-id 20251108_2 --edit          # Edit and fork — create a new session from the edited conversation     goose session --resume --session-id 20251108_2 --fork --edit --history          # Start with extensions     goose session --with-extension &quot;npx -y @modelcontextprotocol/server-memory&quot;          # Name an extension explicitly (tools become memory__*, not npx__*)     goose session --with-extension &quot;memory:npx -y @modelcontextprotocol/server-memory&quot;     goose session --with-builtin developer     goose session --with-streamable-http-extension &quot;http://localhost:8080/mcp&quot;          # Advanced: Mix multiple extension types     goose session \       --with-extension &quot;echo hello&quot; \       --with-streamable-http-extension &quot;http://localhost:8080/mcp&quot; \       --with-builtin &quot;developer&quot;          # Control session behavior     goose session -n my-session --debug --max-turns 25       
 session list [options] ​  
 List all saved sessions. 
  Options:  
   -f, --format &lt;format&gt;  : Specify output format ( text  or  json ). Default is  text  
   --ascending  : Sort sessions by date in ascending order (oldest first) 
   -w, --working_dir &lt;path&gt;  : Filter sessions by working directory 
   -l, --limit &lt;number&gt;  : Limit the number of results 
  Usage:  
      # List all sessions in text format (default)     goose session list          # List sessions in JSON format     goose session list --format json          # Sort sessions by date in ascending order     goose session list --ascending          # Filter sessions by working directory     goose session list -w ~/projects/myapp          # List only the 10 most recent sessions     goose session list --limit 10       
 session remove [options] ​  
 Remove one or more saved sessions. 
  Options:  
   --session-id &lt;session_id&gt;  : Remove a specific session by its session ID 
   -n, --name &lt;name&gt;  : Remove a specific session by its name 
   -r, --regex &lt;pattern&gt;  : Remove sessions matching a regex pattern 
   --path &lt;path&gt;  : Remove a specific session by its file path (legacy) 
  Usage:  
      # Interactive removal (prompts you to choose sessions)     goose session remove          # Remove a specific session by ID     goose session remove --session-id 20251108_3          # Remove a specific session by name     goose session remove -n my-project          # Remove all sessions starting with &quot;project-&quot;     goose session remove -r &quot;project-.*&quot;          # Remove all sessions containing &quot;migration&quot;     goose session remove -r &quot;.*migration.*&quot;       
        caution   Session removal is permanent and cannot be undone. goose will show which sessions will be removed and ask for confirmation before deleting.   
 session rename [options] ​  
 Rename a saved session. If no session ID is provided, goose will prompt you to select a session interactively. 
  Options:  
   --session-id &lt;session_id&gt;  : Rename a specific session by its session ID (e.g.,  20251108_3 ) 
   -n, --new-name &lt;name&gt;  : The new name for the session (required) 
  Usage:  
      # Rename a specific session by ID     goose session rename --session-id 20251108_3 --new-name my-project          # Interactive selection (prompts you to choose a session)     goose session rename --new-name my-project       
 session export [options] ​  
 Export sessions in different formats for backup, sharing, migration, or documentation purposes. 
  Options:  
   --session-id &lt;session_id&gt;  : Export a specific session by ID 
   -n, --name &lt;name&gt;  : Export a specific session by name 
   --path &lt;path&gt;  : Export a specific session by file path (legacy) 
   -o, --output &lt;file&gt;  : Save exported content to a file (default: stdout) 
   --format &lt;format&gt;  : Output format:  markdown ,  json ,  yaml . Default is  markdown  
  Export Formats:  
   json  : Complete session backup preserving all data including conversation history, metadata, and settings 
   yaml  : Complete session backup in YAML format 
   markdown  : Default format that creates a formatted, readable version of the conversation for documentation and sharing 
  Usage:  
      # Interactive export     goose session export          # Export specific session as JSON for backup     goose session export -n my-session --format json -o session-backup.json          # Export specific session as readable markdown     goose session export -n my-session -o session.md          # Export to stdout in different formats     goose session export --session-id 20251108_4 --format json     goose session export -n my-session --format yaml          # Export session by path (legacy)     goose session export --path ./my-session.jsonl -o exported.md       
 session diagnostics [options] ​  
 Generate a comprehensive diagnostics JSON report for troubleshooting issues with a specific session. 
  Options:  
   --session-id &lt;session_id&gt;  : Generate diagnostics for a specific session by ID 
   -n, --name &lt;name&gt;  : Generate diagnostics for a specific session by name 
   --path &lt;path&gt;  : Generate diagnostics for a specific session by file path (legacy) 
   -o, --output &lt;file&gt;  : Save diagnostics report to a specific file path (default:  diagnostics_{session_id}.json ) 
  What&#x27;s included:  
  System Information : App version, operating system, architecture, and timestamp 
  Session Data : Complete conversation messages and history for the specified session 
  Configuration Files : Your  configuration files  (if they exist) 
  Log Files : Recent application logs for debugging 
  Usage:  
      # Generate diagnostics for a specific session by ID     goose session diagnostics --session-id 20251108_5          # Generate diagnostics for a session by name     goose session diagnostics -n my-project-session          # Save diagnostics to a custom location     goose session diagnostics --session-id 20251108_5 -o /path/to/my-diagnostics.json          # Interactive selection (prompts you to choose a session)     goose session diagnostics       
        Privacy Notice   Diagnostics reports contain your session messages and system information. If your session includes sensitive data (API keys, personal information, proprietary code), review the contents before sharing publicly.   
        tip   Generate diagnostics before reporting bugs to provide technical details that help with faster resolution. The JSON file can be attached to GitHub issues or shared with support.   
 Task Execution ​  
 run [options] ​  
 Execute commands from an instruction file or stdin. Check out the  full guide  for more info. 
  Input Options:  
   -i, --instructions &lt;FILE&gt;  : Path to instruction file containing commands. Use  -  for stdin 
   -t, --text &lt;TEXT&gt;  : Input text to provide to goose directly 
   --system &lt;TEXT&gt;  : Provide additional system instructions to customize the agent&#x27;s behavior 
   --recipe &lt;RECIPE_FILE_NAME&gt; &lt;OPTIONS&gt;  : Load a custom recipe in current session 
   --params &lt;KEY=VALUE&gt;  : Key-value parameters to pass to the recipe file. Can be specified multiple times 
   --sub-recipe &lt;RECIPE&gt;  : Specify sub-recipes to include alongside the main recipe. Can be specified multiple times 
  Session Options:  
   -s, --interactive  : Continue in interactive mode after processing initial input 
   -n, --name &lt;name&gt;  : Name for this run session (e.g.  daily-tasks ) 
   -r, --resume  : Resume from a previous run 
   --path &lt;PATH&gt;  : Path for this run session (e.g.  ./playground.jsonl ). Used for legacy file-based session storage. 
   --container &lt;container_id&gt;  : Run extensions  inside a Docker container . 
   --no-session  : Run goose commands without creating or storing a session file 
  Extension Options:  
   --with-extension &lt;COMMAND&gt;  : Add stdio extensions (can be used multiple times) 
   --with-streamable-http-extension &lt;URL&gt;  : Add remote extensions over Streamable HTTP (can be used multiple times) 
   --with-builtin &lt;name&gt;  : Add builtin extensions by name (e.g., &#x27;developer&#x27; or multiple: &#x27;developer,github&#x27;) 
  Control Options:  
   --debug  : Output complete tool responses, detailed parameter values, and full file paths 
   --max-tool-repetitions &lt;NUMBER&gt;  : Maximum number of times the same tool can be called consecutively with identical parameters. Helps prevent infinite loops 
   --max-turns &lt;NUMBER&gt;  : Maximum number of turns allowed without user input (default: 1000) 
   --explain  : Show a recipe&#x27;s title, description, and parameters 
   --render-recipe  : Print the rendered recipe instead of running it 
   -q, --quiet  : Quiet mode. Suppress non-response output, printing only the model response to stdout 
   --output-format &lt;FORMAT&gt;  : Output format ( text ,  json , or  stream-json ). Default is  text . Use JSON structured output for automation and scripting:  json  for results after completion,  stream-json  for events as they occur 
   --provider  : Specify the provider to use for this session (overrides environment variable) 
   --model  : Specify the model to use for this session (overrides environment variable) 
  Usage:  
      # Run from instruction file     goose run --instructions plan.md          # Load a recipe with a prompt that goose executes and then exits       goose run --recipe recipe.yaml          # Load a recipe and stay in an interactive session     goose run --recipe recipe.yaml --interactive          # Load a recipe in debug mode     goose run --recipe recipe.yaml --debug          # Show recipe details     goose run --recipe recipe.yaml --explain          # Run a recipe with parameters     goose run --recipe recipe.yaml --params environment=production --params region=us-west-2          # Run instructions from a file without session storage     goose run --no-session -i instructions.txt          # Run with a specified provider and model     goose run --provider anthropic --model claude-4-sonnet -t &quot;initial prompt&quot;          # Run with limited turns before prompting user     goose run --recipe recipe.yaml --max-turns 10       
 recipe ​  
 Used to validate recipe files, manage recipe sharing, list available recipes, and open recipes in goose desktop. 
  Commands:  
   deeplink &lt;RECIPE_NAME&gt;  : Generate a shareable link for a recipe file 
   -p, --param &lt;KEY=VALUE&gt;  : Pre-fill recipe parameter (can be specified multiple times) 
   list [OPTIONS]  : List all available recipes from local directories and configured GitHub repositories 
   --format &lt;FORMAT&gt;  : Output format ( text  or  json ). Default is  text  
   -v, --verbose  : Show verbose information including recipe titles and full file paths 
   open &lt;RECIPE_NAME&gt;  : Open a recipe file directly in goose desktop 
   -p, --param &lt;KEY=VALUE&gt;  : Pre-fill recipe parameter (can be specified multiple times) 
   validate &lt;RECIPE_NAME&gt;  : Validate a recipe file 
  Usage:  
      # Generate a shareable link     goose recipe deeplink my-recipe.yaml          # Generate a deeplink and provide parameter values     goose recipe deeplink my-recipe.yaml -p environment=production -p region=us-west-2          # List all available recipes     goose recipe list          # List recipes with detailed information     goose recipe list --verbose          # List recipes in JSON format for automation     goose recipe list --format json          # Open a recipe in goose desktop     goose recipe open my-recipe.yaml          # Open a recipe by name     goose recipe open my-recipe          # Open a recipe and provide parameter value     goose recipe open my-recipe --param name=myproject          # Validate a recipe file     goose recipe validate my-recipe.yaml          # Get help about recipe commands     goose recipe help       
 plugin ​  
 Install and update git-backed plugins that provide skills or other Open Plugins components. 
  Commands:  
   install [OPTIONS] &lt;URL&gt;  : Install a plugin from a git repository URL 
   --auto-update  : Automatically check for updates before plugin skills are loaded 
   update &lt;NAME&gt;  : Update an installed git-backed plugin by name 
  Usage:  
      # Install a plugin from a git repository     goose plugin install https://github.com/example/my-goose-plugin.git          # Install a plugin and enable automatic update checks     goose plugin install --auto-update https://github.com/example/my-goose-plugin.git          # Update an installed plugin manually     goose plugin update my-plugin       
 Installed plugins are stored under  ~/.agents/plugins/&lt;plugin-name&gt;/ . For more about plugin-provided skills, hooks, and update behavior, see the  Plugins guide . 
 skills ​  
 List skills available to the goose agent. 
  Commands:  
   list  : List installed and discoverable skills, including token counts and source locations 
  Usage:  
      goose skills list       
 local-models ​  
 Search, download, list, and delete local inference models. 
        info   This command is available in goose builds that include local inference support.   
  Commands:  
   search &lt;QUERY&gt;  : Search Hugging Face for compatible GGUF and MLX models 
   -l, --limit &lt;NUMBER&gt;  : Maximum number of results to show. Defaults to  10  
   download &lt;SPEC&gt;  : Download and register a model from a search result, such as  user/repo:Q4_K_M  
   list  : List downloaded local models 
   delete &lt;ID&gt;  : Delete a downloaded local model 
  Alias:   lm  
  Usage:  
      # Search for local models     goose local-models search qwen --limit 5          # Download a model from a search result     goose local-models download &#x27;user/repo:Q4_K_M&#x27;          # List downloaded models     goose local-models list          # Delete a downloaded model     goose local-models delete user/repo:Q4_K_M       
 schedule ​  
 Automate recipes by running them on a  schedule . 
  Commands:  
  add &lt;OPTIONS&gt; : Create a new scheduled job. Copies the current version of the recipe to  ~/.local/share/goose/scheduled_recipes  
  list : View all scheduled jobs 
  remove : Delete a scheduled job 
  sessions : List sessions created by a scheduled recipe 
  run-now : Run a scheduled recipe immediately 
  cron-help : Show cron expression examples and help 
  Options:  
  --schedule-id &lt;NAME&gt; : A unique ID for the scheduled job (e.g.  daily-report ) 
  --cron &quot;* * * * * *&quot; : Specifies when a job should run using a  cron expression  
  --recipe-source &lt;PATH&gt; : Path to the recipe YAML file 
  -l, --limit &lt;NUMBER&gt; : Max number of sessions to display when using the  sessions  command 
  Usage:  
      goose schedule &lt;COMMAND&gt;          # Add a new scheduled recipe which runs every day at 9 AM     goose schedule add --schedule-id daily-report --cron &quot;0 0 9 * * *&quot; --recipe-source ./recipes/daily-report.yaml          # List all scheduled jobs     goose schedule list          # List the 10 most recent goose sessions created by a scheduled job     goose schedule sessions --schedule-id daily-report -l 10          # Run a recipe immediately     goose schedule run-now --schedule-id daily-report          # Remove a scheduled job     goose schedule remove --schedule-id daily-report       
 mcp ​  
 Run an enabled MCP server specified by  &lt;name&gt;  (e.g.  &#x27;Google Drive&#x27; ). 
  Usage:  
      goose mcp &lt;name&gt;       
 acp ​  
 Run goose as an Agent Client Protocol (ACP) agent server over stdio. This enables goose to work with ACP-compatible clients like Zed. 
 ACP is an emerging protocol specification that standardizes communication between AI agents and client applications, making it easier for clients to integrate with various AI agents. 
  Options:  
   --enable-scheduler  : Enable scheduled recipe execution. Disabled by default. 
  Usage:  
      goose acp       
        info   This command is automatically invoked by ACP-compatible clients and is not typically run directly by users. The client manages the lifecycle of the  goose acp  process. See  Set up goose in Zed  for an editor setup example, or  Build an app over ACP  to create your own client.   
        Unattended environments   goose uses the system keyring by default. On macOS, reading a credential may display a Keychain authorization prompt. If your ACP client runs goose without a user available to respond, keyring access can block indefinitely.  Disable keyring access for that process and provide provider credentials through environment variables:       GOOSE_DISABLE_KEYRING=1 OPENAI_API_KEY=&#x27;...&#x27; goose acp         
 serve [options] ​  
 Start goose as an Agent Client Protocol (ACP) server over HTTP and WebSocket. 
  Options:  
   --host &lt;HOST&gt;  : Host to bind to. Defaults to  127.0.0.1  
   --port &lt;PORT&gt;  : Port to listen on. Defaults to  3284  
   --with-builtin &lt;NAME&gt;  : Enable built-in extensions by name. Can be passed multiple times or as a comma-separated list. Defaults to  developer  when omitted. 
   --dangerously-unauthenticated  : Run without ACP authentication. Use only for local trusted clients. 
   --enable-scheduler  : Enable scheduled recipe execution. Disabled by default. 
  Usage:  
      # Set a secret before starting the server     export GOOSE_SERVER__SECRET_KEY=$(openssl rand -hex 32)          # Start the ACP server on localhost:3284     goose serve          # Bind to a different host and port     goose serve --host 0.0.0.0 --port 3284          # Start with specific built-in extensions     goose serve --with-builtin developer,memory       
        warning    goose serve  requires  GOOSE_SERVER__SECRET_KEY  unless you pass  --dangerously-unauthenticated . Only use  --dangerously-unauthenticated  with local trusted clients.   
 Terminal Integration ​  
 term ​  
 Set up and use terminal-integrated sessions. Terminal integration gives each shell a persistent goose session through  AGENT_SESSION_ID , and can create the  @goose  and  @g  aliases. 
  Commands:  
   init &lt;SHELL&gt;   - Print the shell integration script for  bash ,  zsh ,  fish ,  nu , or  powershell  
   run &lt;PROMPT...&gt;   - Send a prompt to the terminal-integrated session 
   info   - Print compact session information for shell prompt integration 
  Options:  
   -n, --name &lt;NAME&gt;   - Set the terminal session name when running  init  
   --default   - Ask goose to handle unknown commands in supported shells 
  Usage:  
      # Set up zsh integration     eval &quot;$(goose term init zsh)&quot;          # Set up zsh integration and ask goose about unknown commands     eval &quot;$(goose term init zsh --default)&quot;          # Set up nushell integration     let init = ($nu.cache-dir | path join &quot;goose-term-init.nu&quot;)     goose term init nu | save --force $init     source $init          # Send a prompt to the current terminal session     goose term run why did the last command fail          # Print session info for prompt integration     goose term info       
 @goose / @g ​  
 Ask goose questions directly from your shell prompt, with command history included in the context. These aliases are created by  goose term init  when you set up  terminal integration . 
  Examples:  
      # Ask questions with command history context     @goose create a python script to process these files     @goose create a PR description summarizing these changes     @g how do I fix these permission denied errors?       
 Interactive Session Features ​  
 Slash Commands ​  
 Once you&#x27;re in an interactive session (via  goose session  or  goose run --interactive ), you can use these slash commands. All commands support tab completion. Press  / + &lt;Tab&gt;  to cycle through available commands. 
  Available Commands:  
   /?  or  /help   - Display the help menu 
   /builtin &lt;names&gt;   - Add builtin extensions by name (comma-separated) 
   /clear   - Clear the current chat history 
   /exit  or  /quit   - Exit the session 
   /extension &lt;command&gt;   - Add a stdio extension (format: ENV1=val1 command args...) 
   /mode &lt;name&gt;   - Set the goose mode to use (&#x27;auto&#x27;, &#x27;approve&#x27;, &#x27;chat&#x27;, &#x27;smart_approve&#x27;) 
   /model [name]   - Show the current model, or switch models for this session while keeping the same provider 
   /model --provider &lt;name&gt; [model]   - Switch to a different provider, optionally specifying a model 
   /prompt &lt;n&gt; [--info] [key=value...]   - Get prompt info or execute a prompt 
   /prompts [--extension &lt;name&gt;]   - List all available prompts, optionally filtered by extension 
   /compact   - Compact and summarize the current conversation to reduce context length while preserving key information 
   /r   - Toggle full tool output display (show complete tool parameters without truncation) 
   /skills [&lt;name&gt;...]   - List available skills, or load one or more skills by name 
   /status   - Show the current session ID, model, provider, mode, and token usage. Use the ID to resume the same session in another client, or with  goose session --resume --session-id &lt;session_id&gt;  in the CLI. 
   /t   - Toggle between  light ,  dark , and  ansi  themes.  More info . 
   /t &lt;name&gt;   - Set theme directly (light, dark, ansi) 
  Examples:  
      # List all prompts from the developer extension     /prompts --extension developer          # Switch to approve mode     /mode approve          # Add a builtin extension during the session     /builtin developer          # Clear the current conversation history     /clear       
 You can also create  custom slash commands for running recipes  in goose Desktop or the CLI. 
 Themes ​  
 The  /t  command controls the syntax highlighting theme for markdown content in goose CLI responses. This affects the styles used for headers, code blocks, bold/italic text, and other markdown elements in the response output. 
  Commands:  
  /t  - Cycles through themes:  light  →  dark  →  ansi  →  light  
  /t light  - Sets  light  theme (subtle light colors) 
  /t dark  - Sets  dark  theme (subtle darker colors) 
  /t ansi  - Sets  ansi  theme (most visually distinct option with brighter colors) 
  Configuration:  
 The default theme is  dark  
 The theme setting is saved to the  configuration file  as  GOOSE_CLI_THEME  and persists between sessions 
 The saved configuration can be overridden for the session using the  GOOSE_CLI_THEME   environment variable  
  Custom Syntax Highlighting:  
 You can customize the underlying syntax highlighting theme used for code blocks by setting: 
  GOOSE_CLI_LIGHT_THEME  - Theme used when in light mode (default: &quot;GitHub&quot;) 
  GOOSE_CLI_DARK_THEME  - Theme used when in dark mode (default: &quot;zenburn&quot;) 
 These accept any  bat theme name . Popular options include &quot;Dracula&quot;, &quot;Nord&quot;, &quot;Solarized (light)&quot;, &quot;Solarized (dark)&quot;, &quot;OneHalfDark&quot;, and &quot;Monokai Extended&quot;. Run  bat --list-themes  to see all available themes. 
        info   Syntax highlighting styles only affect the font, not the overall terminal interface. The  light  and  dark  themes have subtle differences in font color and weight.  The goose CLI theme is independent from the goose Desktop theme.   
  Examples:  
      # Set ANSI theme for the session via environment variable     export GOOSE_CLI_THEME=ansi     goose session --name use-custom-theme          # Toggle theme during a session     /t          # Set the light theme during a session     /t light       
 Navigation and Controls ​  
 Keyboard Shortcuts ​  
  Session Control:  
   Ctrl+C   - Clear the current line if text is entered, interrupt the current request if processing, or exit the session if line is empty 
   Ctrl+J   - Add a newline. Can customize the character via  GOOSE_CLI_NEWLINE_KEY  in the  config file  (e.g.  GOOSE_CLI_NEWLINE_KEY: n ) or as an  environment variable . Avoid &quot;c&quot; and common terminal shortcuts like &quot;r&quot;, &quot;w&quot;, &quot;z&quot;. 
  Navigation:  
   Cmd+Up/Down arrows   - Navigate through command history 
   Ctrl+R   - Interactive command history search (reverse search).  More info . 
 External Editor Mode ​  
 For composing longer prompts or working with complex code snippets, you can configure goose to use your preferred text editor instead of CLI input. This replaces the standard CLI input and keyboard shortcuts for the entire session. 
  How it works:  
 goose opens your configured editor with a template file 
 Type your prompt after the  # Your prompt:  heading (conversation history is shown below for context) 
 Save the file and close/exit the editor to send your prompt to goose 
 goose processes your prompt and reopens the editor with the response added to the conversation history 
 Repeat steps 2-4 for each message in the conversation 
 You can use any editor that accepts a file path argument, such as vim, nano, emacs, and VS Code. 
  Configuration:  
   Environment Variable  Config File     Applies to the current session only.       # For terminal editors like vim or nano     export GOOSE_PROMPT_EDITOR=vim          # Or for GUI editors like VS Code (use --wait flag)     export GOOSE_PROMPT_EDITOR=&quot;code --wait&quot;          Persists across all sessions unless overridden by the environment variable.  
 Navigate to the goose  configuration file . For example, navigate to  ~/.config/goose/config.yaml  on macOS. 
 Add  GOOSE_PROMPT_EDITOR  and set it to your preferred editor: 
       # For terminal editors like vim or nano         GOOSE_PROMPT_EDITOR  :   vim            # Or for GUI editors like VS Code (use --wait flag)         GOOSE_PROMPT_EDITOR  :   code   -  -  wait          
  Using GUI Editors:  
 GUI editors require a  --wait  or equivalent flag to ensure goose waits for you to finish editing before continuing. Without this flag, the editor opens but goose immediately proceeds as if you&#x27;re done. Terminal editors like vim and nano don&#x27;t need this flag. 
 Command History Search ​  
 The  Ctrl+R  shortcut provides interactive search through your stored CLI  command history . This feature makes it easy to find and reuse recent commands without retyping them. When you type a search term, goose searches backwards through your history for matches. 
  How it works:  
 Press  Ctrl+R  in your goose CLI session 
 Type a search term 
 Navigate through the results using: 
  Ctrl+R  to cycle backwards through earlier matches 
  Ctrl+S  to cycle forward through newer matches 
 Press  Return  (or  Enter ) to run the found command, or  Esc  to cancel 
 For example, instead of retyping this long command: 
      analyze the performance issues in the sales database queries and suggest optimizations       
 Use the  &quot;sales database&quot;  or  &quot;optimization&quot;  search term to find and rerun it. 
  Search tips:  
  Distinctive terms work best : Choose unique words or phrases to help filter the results 
  Partial matches and multiple words are supported : You can search for phrases like  &quot;gith&quot;  and  &quot;run the unit test&quot;  
      Previous  Updating goose    Next  CLI Providers          Flag Naming Conventions    Core Commands    help    configure    info [options]    version    update [options]    completion      Session Management    session [options]    session list [options]    session remove [options]    session rename [options]    session export [options]    session diagnostics [options]      Task Execution    run [options]    recipe    plugin    skills    local-models    schedule    mcp    acp    serve [options]      Terminal Integration    term    @goose / @g        Interactive Session Features    Slash Commands    Themes      Navigation and Controls    Keyboard Shortcuts    External Editor Mode    Command History Search                  Quick Links    Install goose    Extensions    oi-kit      Community    Spotlight    Discord        YouTube        LinkedIn        Twitter / X        BlueSky        Nostr          More    Blog    GitHub           Copyright © 2026 AAIF (Agentic AI Foundation)     
