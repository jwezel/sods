(define-public zlib
  (package
    (name "zlib")
    (version "1.3.1")
    (source
     (origin
       (method url-fetch)
       (uri (list (string-append "http://zlib.net/zlib-"
                                 version ".tar.gz")
                  (string-append "mirror://sourceforge/libpng/zlib/"
                                 version "/zlib-" version ".tar.gz")))
       (sha256
        (base32
         "08yzf8xz0q7vxs8mnn74xmpxsrs6wy0aan55lpmpriysvyvv54ws"))))
    (build-system gnu-build-system)
    (outputs '("out" "static"))
    (arguments
     (list
      #:make-flags
      (if (target-mingw?)
          #~(list #$(string-append "PREFIX=" (%current-target-system) "-")
                  "BINARY_PATH = $(prefix)/bin"
                  "INCLUDE_PATH = $(prefix)/include"
                  "LIBRARY_PATH = $(prefix)/lib"
                  "SHARED_MODE = 1"
                  (string-append "prefix = " #$output))
          #~'())
      #:phases
      #~(modify-phases %standard-phases
          (replace 'configure
            (lambda _
              ;; Zlib's home-made `configure' fails when passed
              ;; extra flags like `--enable-fast-install', so we need to
              ;; invoke it with just what it understand.
              (setenv "CC" #$(cc-for-target))
              ;; 'configure' doesn't understand '--host'.
              #$@(if (%current-target-system)
                     #~((setenv "CHOST" #$(%current-target-system)))
                     #~())

              #$@(if (target-mingw?)
                     #~((rename-file "win32/Makefile.gcc" "Makefile"))
                     #~((invoke "./configure"
                                (string-append "--prefix=" #$output))))))
          (add-after 'install 'move-static-library
            (lambda _
              (with-directory-excursion (string-append #$output "/lib")
                (install-file "libz.a" (string-append #$output:static
                                                      "/lib"))
                (delete-file "libz.a")))))))
    (home-page "https://zlib.net/")
    (synopsis "Compression library")
    (description
     "zlib is designed to be a free, general-purpose, legally unencumbered --
that is, not covered by any patents -- lossless data-compression library for
use on virtually any computer hardware and operating system.  The zlib data
format is itself portable across platforms.  Unlike the LZW compression method
used in Unix compress(1) and in the GIF image format, the compression method
currently used in zlib essentially never expands the data. (LZW can double or
triple the file size in extreme cases.)  zlib's memory footprint is also
independent of the input data and can be reduced, if necessary, at some cost
in compression.")
    (license license:zlib)))
