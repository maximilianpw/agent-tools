{
  writeShellApplication,
  python3,
  nix-prefetch-git,
  git,
  nix,
}:
writeShellApplication {
  name = "agent-skills";
  runtimeInputs = [python3 nix-prefetch-git git nix];
  text = ''exec python3 ${./agent-skills.py} "$@"'';
}
