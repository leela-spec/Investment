URL: https://goose-docs.ai/docs/guides/running-tasks (HTML stripped)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

 Running Tasks | goose | Your open source AI agent                     
     Skip to main content                    Quickstart  oi-kit  Blog  Docs  Tutorials    Discord      GitHub                                         Quickstart       Getting Started         oi-kit       Guides          Managing Sessions          Context Engineering          Recipes          Managing Tools         Updating goose      CLI Commands      CLI Providers      ACP Providers      Configuration Files      Set up goose in Zed      Environment Variables      Quick Tips      Tool Shim       Security          MCP Apps         MCP Elicitation      MCP Roots      Custom Distributions      LLM Rate Limits      Logging System      Usage Data      File Management      Run Tasks      Extension Link Allowlist      Remote Server      Offline Docs      Roaming Agents      Multi-Model Config      Codebase Analysis      Azure AI Foundry      Customizing the Sidebar      VMware Tanzu Platform      VMware Tanzu Platform - CLI Testing Guide      Terminal Integration         Tutorials          MCP Servers          Architecture Overview          Experimental          Troubleshooting                              Guides     Run Tasks      On this page     Running Tasks           Copy page              When working with the goose CLI, you can pass files and instructions to the  goose run  command to execute tasks and workflows. This could be a simple one-liner command or a complex set of instructions stored in a file. 
 Basic Usage ​  
 The  goose run  command starts a new session, begins executing using any arguments provided and exits the session automatically once the task is complete. 
 There are multiple ways to run tasks with goose; check out the  list of options . 
 Text in the command ​  
      goose run -t &quot;your instructions here&quot;       
 Using the  -t  flag, one is able to pass a text instruction directly to the command. This is great for quick, one-off commands where you do not need an interactive session with goose. The instructions will be executed, and the session will end. An example usage could be using in a CI/CD pipeline or running alongside other scripts. 
 Using an instruction file ​  
 If you have a complex set of instructions or a workflow that you want to automate, you can store them in a file and pass it to the  goose run  command: 
      goose run -i instructions.md       
 Here&#x27;s an example of an instruction file that runs a security audit on project dependencies: 
      #   Dependency Security Audit              1.   Analyze project dependencies:          -   Check package.json and requirements.txt files          -   List all dependencies with versions          -   Identify outdated packages            2.   Security check:          -   Run npm audit (for JavaScript packages)          -   Check for known vulnerabilities in Python packages          -   Identify dependencies with critical security issues            3.   Create an upgrade plan:          -   List packages requiring immediate updates          -   Note breaking changes in latest versions          -   Estimate impact of required updates          Save findings in &#x27;security_audit.md&#x27; with severity levels highlighted.       
 With stdin ​  
 You can also pass instructions to goose using standard input via  -i - . This is useful when you want to pipe commands from another tool or script into goose. 
 Simple echo pipe ​  
      echo &quot;What is 2+2?&quot; | goose run -i -       
 Multi-line instructions ​  
      cat &lt;&lt; EOF | goose run -i -     Please help me with these tasks:     1. Calculate 15% of 85     2. Convert 32°C to Fahrenheit     EOF       
 Key Features ​  
 Interactive Mode ​  
 If you don&#x27;t want goose to exit at the end of the task, you can pass the  -s  or  --interactive  flag to start an interactive session after processing your initial commands: 
      goose run -i instructions.txt -s       
 This is useful when you want to continue working with goose after your initial commands are processed. 
 Session Management ​  
 You can name and manage your sessions: 
      # Start a new named session     goose run -n my-project -t &quot;initial instructions&quot;          # Resume a previous session     goose run -n my-project -r       
 You can also run commands without creating or storing a session file by using the  --no-session  flag. This is useful for automated scripts, or one-off tasks where you don&#x27;t need to maintain the conversation history or state. This flag routes the session output to a temporary null path ( /dev/null  on Unix or  NUL  on Windows), and discards it when complete. 
      # Run a command without creating a session file     goose run --no-session -t &quot;your command here&quot;       
 Set Provider and Model ​  
 You can run goose sessions with a specific provider and model, which overrides the provider and model settings in your  environment variables . 
      goose run --provider anthropic --model claude-4-sonnet -t &quot;initial prompt&quot;       
 Working with Extensions ​  
 If you want to ensure specific extensions are available when running your task, you can indicate this with arguments. This can be done using the  --with-extension ,  --with-remote-extension ,  --with-streamable-http-extension , or  --with-builtin  flags: 
 Using built-in extensions e.g developer and computercontroller extensions 
      goose run --with-builtin &quot;developer,computercontroller&quot; -t &quot;your instructions&quot;       
 Using custom extensions 
      goose run --with-extension &quot;ENV1=value1 custom-extension-args&quot; -t &quot;your instructions&quot;       
 Using streamable HTTP extensions 
      goose run --with-streamable-http-extension &quot;https://example.com/streamable&quot; -t &quot;your instructions&quot;       
 Debug Mode ​  
 When troubleshooting or developing complex workflows, you can enable debug mode to get more detailed information about tool execution. The  --debug  flag provides: 
 Complete tool responses 
 Detailed parameter values 
 Full file paths 
 Debug mode can be useful when: 
 Developing new automation scripts 
 Troubleshooting extension behavior 
 Verifying tool parameters and responses 
      # Run a task with debug output enabled     goose run --debug -t &quot;your instructions&quot;          # Debug a recipe execution     goose run --debug --recipe recipe.yaml       
 JSON Output Format ​  
 For automation, scripting, and CI/CD integration, you can get structured output from  goose run  using the  --output-format  flag: 
  json  - Complete JSON output after execution finishes (best for CI pipelines, logging) 
  stream-json  - Real-time structured output as events occur (best for progress monitoring, long-running tasks) 
      # Run with JSON output for automation     goose run --output-format json -t &quot;your instructions&quot;          # Stream JSON events in real-time     goose run --output-format stream-json -t &quot;your instructions&quot;          # Run a recipe with JSON output     goose run --output-format json --recipe recipe.yaml          # Combine with other options     goose run --output-format json --no-session -t &quot;automated task&quot;       
 The JSON output includes: 
 Session metadata and execution results 
 Tool outputs and any errors 
 Structured data suitable for parsing by scripts and CI/CD pipelines 
 Common Use Cases ​  
 Running Script Files ​  
 Create an instruction file (e.g.,  build-script.txt ): 
      Check the current branch     Run the test suite     Build the documentation       
 Then run it: 
      goose run -i build-script.txt       
 Quick Commands ​  
 For one-off commands, use the text option: 
      goose run -t &quot;Create a CHANGELOG.md entry comparing current git branch with main&quot;       
 Development Workflows ​  
 Start a session with specific extensions: 
      goose run --with-builtin &quot;developer,git&quot; -n dev-session -s       
 Combining Options ​  
 You can combine multiple options to create powerful workflows: 
      # Complex example combining multiple options     goose run \       --with-builtin &quot;developer,git&quot; \       --with-extension &quot;API_KEY=xyz123 custom-tool&quot; \       -n project-setup \       -t &quot;Initialize project&quot;        
 This command: 
 Loads the developer and git built-in extensions 
 Adds a custom extension with an API key 
 Names the session &quot;project-setup&quot; 
 Starts with &quot;Initialize project&quot; instruction 
 Exits automatically after processing the command. 
      Previous  File Management    Next  Extension Link Allowlist          Basic Usage    Text in the command    Using an instruction file    With stdin      Key Features    Interactive Mode    Session Management    Set Provider and Model    Working with Extensions    Debug Mode    JSON Output Format      Common Use Cases    Running Script Files    Quick Commands    Development Workflows    Combining Options                  Quick Links    Install goose    Extensions    oi-kit      Community    Spotlight    Discord        YouTube        LinkedIn        Twitter / X        BlueSky        Nostr          More    Blog    GitHub           Copyright © 2026 AAIF (Agentic AI Foundation)     
