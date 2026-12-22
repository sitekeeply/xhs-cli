class XhsCli < Formula
  desc "Xiaohongshu CLI and MCP server"
  homepage "https://github.com/sitekeeply/xhs-cli"
  url "https://github.com/sitekeeply/xhs-cli/releases/download/v0.2.0/xhs-cli-v0.2.0-macos.tar.gz"
  sha256 "83db3aed79f9f6e006f09cb40ff1b8ae7ed8effeaaa92bd032f90f60bb52171b"
  version "0.2.0"
  license "MIT"

  depends_on "python@3.12"

  def install
    libexec.install "xhs.py", "mcp_server.py", "requirements.txt"
    libexec.install Dir["xhs_actions.py", "mcp_local_service.py", "VERSION"]
    system "python3.12", "-m", "venv", libexec/".venv"
    system libexec/".venv/bin/pip", "install", "-q", "-r", libexec/"requirements.txt"
    system libexec/".venv/bin/playwright", "install", "--only-shell", "chromium"
    (bin/"xhs-cli").write <<~EOS
      #!/bin/bash
      exec "#{libexec}/.venv/bin/python" "#{libexec}/xhs.py" "$@"
    EOS
  end

  service do
    run [opt_libexec/".venv/bin/python", opt_libexec/"mcp_server.py", "--http", "18060"]
    keep_alive true
    log_path var/"log/xhs-mcp.log"
    error_log_path var/"log/xhs-mcp.log"
  end

  test do
    assert_match "usage", shell_output("#{bin}/xhs-cli --help")
  end
end
