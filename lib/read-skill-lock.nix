{
  pkgs,
  lockFile,
}: let
  inherit (pkgs) lib;
  lock = builtins.fromJSON (builtins.readFile lockFile);
  matches = pattern: value: builtins.isString value && builtins.match pattern value != null;
  component = matches "[a-zA-Z0-9._-]+";
  validPath = path: lib.all (part: component part && !(lib.elem part ["." ".." ".git"])) (lib.splitString "/" path);
  resolve = id: entry:
    if removeAttrs entry ["repo" "path" "rev" "hash" "harnesses"] != {}
    then throw "agent-skills: unknown field in `${id}` in ${toString lockFile}"
    else if !(matches "[a-z0-9]+(-[a-z0-9]+)*" id && matches "[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9._-]*" entry.repo && validPath entry.path && matches "[0-9a-f]{40}" entry.rev && matches "sha256-[A-Za-z0-9+/]{43}=" entry.hash)
    then throw "agent-skills: invalid lock entry `${id}` in ${toString lockFile}"
    else {
      harnesses = entry.harnesses or null;
      source = pkgs.fetchgit {
        url = "https://github.com/${entry.repo}.git";
        inherit (entry) rev hash;
        rootDir = entry.path;
        sparseCheckout = ["/${entry.path}/"];
        fetchSubmodules = false;
      };
    };
in
  if lock.version != 1
  then throw "agent-skills: unsupported lock version in ${toString lockFile}"
  else lib.mapAttrs resolve lock.skills
