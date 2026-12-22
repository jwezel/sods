pkg:
let
  # Wrapper derivations (for example ``telegram-desktop.override``) carry the
  # metadata and outputs but leave ``src`` on their ``unwrapped`` build.
  packageWithSource = value:
    if (value.src or null) != null then value
    else if value ? unwrapped then packageWithSource value.unwrapped
    else value;
  effective = packageWithSource pkg;
  nativeInputs = effective.nativeBuildInputs or [ ];
  inputNames = map (x: x.pname or x.name or "") nativeInputs;
  hasInput = name: builtins.elem name inputNames;
  src = effective.src or null;
  meta = pkg.meta or { };
  srcUrl =
    if src == null then null
    else if src ? url then src.url
    else if (src.urls or [ ]) != [ ] then builtins.head src.urls
    else null;
  srcUrls =
    if src == null then [ ]
    else (src.urls or (if srcUrl == null then [ ] else [ srcUrl ]));
  licenseValue = meta.license or "";
  license =
    if licenseValue == "" then ""
    else if builtins.isString licenseValue then licenseValue
    else if builtins.isList licenseValue then
      builtins.concatStringsSep " OR " (
        map (item: if builtins.isString item then item else (item.spdxId or "")) licenseValue
      )
    else (licenseValue.spdxId or "");
  homepageValue = meta.homepage or "";
  homepage =
    if builtins.isList homepageValue then builtins.concatStringsSep " " homepageValue
    else homepageValue;
  formatValue = effective.format or "";
  buildSystem =
    if hasInput "cmake" then "cmake"
    else if (effective ? cargoDeps) || hasInput "cargo" || hasInput "rustc" then "cargo"
    else if hasInput "meson" || hasInput "ninja" then "meson"
    else if builtins.isString formatValue && formatValue == "pyproject" then "pyproject"
    else if (effective ? configureFlags) || hasInput "autoconf" || hasInput "automake" || hasInput "gnu-config" then "gnu"
    else "unknown";
in
{
  attr = pkg.pname or pkg.name or "";
  name = pkg.name or "";
  pname = pkg.pname or "";
  version = pkg.version or "";
  description = meta.description or "";
  homepage = homepage;
  license = license;
  buildSystem = buildSystem;
  outputs = pkg.outputs or [ "out" ];
  source =
    if src == null then null
    else {
      name = src.name or "";
      url = srcUrl;
      urls = srcUrls;
      sha256 = src.outputHash or "";
      outputHashAlgo = src.outputHashAlgo or "";
      outputHashMode = src.outputHashMode or "flat";
      rev = src.rev or "";
      submodules = src.fetchSubmodules or false;
    };
}
