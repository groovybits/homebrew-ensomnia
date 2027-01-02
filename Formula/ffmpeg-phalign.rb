class FfmpegPhalign < Formula
  desc "Separate FFmpeg build with FrameAlign, PHAlign, AudioAlign, AVAlign and VMAF"
  homepage "https://github.com/groovybits/ffmpeg-phalign"
  url "https://ffmpeg.org/releases/ffmpeg-9.0.1.tar.xz"
  version "1.2.0"
  sha256 "cf38e0e28c7e5605942c4a77755349b0145804a397af37eb1fb4c77cb237f635"
  license "LGPL-2.1-or-later"

  # Keep FFmpeg's pkg-config flags, including the nested include/libvmaf
  # directory used by the compiler after the successful configure check.
  env :std

  depends_on "groovybits/ensomnia/framealign" => :build
  depends_on "nasm" => :build if Hardware::CPU.intel?
  depends_on "pkgconf" => :build
  depends_on "dav1d"
  depends_on "libvmaf"
  depends_on :macos

  resource "bridge" do
    url "https://github.com/groovybits/ffmpeg-phalign/archive/b77ca6c6aedfe15be8e7457ad14cb77636695516.tar.gz"
    version "1.2.0"
    sha256 "19ceb256bc11536f22216cc1109540d4956e763f9fecaf4d0dcec01028f6d397"
  end

  def install
    # Resolve the declared media libraries even when the builder reuses
    # existing kegs and Homebrew supplies only the system pkg-config path.
    ENV.prepend_path "PATH", Formula["pkgconf"].opt_bin
    %w[dav1d libvmaf].each do |name|
      ENV.prepend_path "PKG_CONFIG_PATH", Formula[name].opt_lib/"pkgconfig"
    end
    core = Formula["groovybits/ensomnia/framealign"]
    odie "Upgrade FrameAlign to the same suite first" unless core.version == version &&
      (core.opt_libexec/"core-revision").read.strip == "8d71cd2f55f715a9f59ef4d75aa31fdd53f71a60"
    cp core.opt_libexec/"libframealign.a", buildpath
    resource("bridge").stage buildpath/"bridge"
    %w[bridge audio].each do |name|
      system "/usr/bin/patch", "-p1", "-i", buildpath/"bridge/#{name}.patch"
    end
    %w[vf_phalign.c vf_framealign.c af_audioalign.c audioalign.h].each do |name|
      cp buildpath/"bridge"/name, buildpath/"libavfilter"
    end
    # Homebrew libvmaf 3.2.1 reports 3.2.0 in both its .pc file and the JSON log.
    vmaf = PkgVersion.parse(Formula["libvmaf"].opt_prefix.realpath.basename.to_s)
    odie "Upgrade the libvmaf formula to 3.2.1 or newer" if vmaf.version < Version.new("3.2.1")
    system "./configure", "--extra-cflags=-DFRAMEALIGN_TRACE -DFRAMEALIGN_REGIONAL -DFRAMEALIGN_CLOCK_RUNS -DFRAMEALIGN_EVENTS -DFRAMEALIGN_CLI_DEFAULTS",
           "--extra-version=framealign-1.2.0",
           "--disable-autodetect",
           "--disable-debug",
           "--disable-doc",
           "--disable-ffplay",
           "--disable-ffprobe",
           "--enable-libvmaf",
           "--enable-libdav1d",
           "--enable-zlib",
           "--enable-securetransport",
           "--disable-avdevice",
           "--disable-encoders",
           "--enable-encoder=wrapped_avframe,rawvideo,ffv1,png,pcm_s16le,pcm_f32le,aac",
           "--disable-decoders",
           "--enable-decoder=h264,hevc,ffv1,rawvideo,wrapped_avframe,png,mjpeg,vp9,mpeg2video,libdav1d,pcm_s16le,pcm_s24le,pcm_f32le,aac,mp3,flac,ac3",
           "--disable-filters",
           "--enable-filter=framealign,phash,phalign,settb,psnr,ssim,libvmaf,split,scale,format,showinfo,metadata,setpts,trim,select,null,nullsink,testsrc2,color,concat,xstack,hstack,fps,loop,drawbox,aresample,anull,extractplanes,vstack,audioalign,avalign,aformat,asplit,atrim,asetpts,anullsrc,ashowinfo,anullsink,volume,sine,adelay,apad,setfield",
           "--enable-muxer=framecrc"
    system "make", "ffmpeg", "EXTRALIBS-ffmpeg=libframealign.a"
    bin.install "ffmpeg" => "ffmpeg-phalign"
    doc.install "bridge/NOTICE", "bridge/LICENSE", "COPYING.LGPLv2.1"
  end

  test do
    program = bin/"ffmpeg-phalign"
    assert_match "9.0.1-framealign-1.2.0", shell_output("#{program} -version")
    %w[framealign avalign].each do |name|
      assert_match(/buffer_mib.*default 2048/, shell_output("#{program} -hide_banner -h filter=#{name}"))
    end
    filters = shell_output("#{program} -hide_banner -filters")
    %w[framealign phalign phash audioalign avalign libvmaf].each do |name|
      assert_match(/\s#{name}\s/, filters)
    end
    graph = "testsrc2=s=192x108:r=16:d=1,split[a][b];[a][b]framealign[c][d];[c][d]psnr=stats_file=quality.log[out]"
    system program, "-nostdin", "-v", "error", "-filter_complex", graph, "-map", "[out]", "-f", "null", "-"
    assert_equal 16, (testpath/"quality.log").readlines.length
    metric = graph.sub("psnr=stats_file=quality.log", "libvmaf=log_fmt=json:log_path=metrics.json")
    system program, "-nostdin", "-v", "error", "-filter_complex", metric, "-map", "[out]", "-f", "null", "-"
    assert_equal 16, JSON.parse((testpath/"metrics.json").read).fetch("frames").length
  end
end
