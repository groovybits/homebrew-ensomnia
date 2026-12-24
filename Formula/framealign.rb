class Framealign < Formula
  desc "Match corresponding frames and measure relative audio and video timing"
  homepage "https://github.com/groovybits/framealign"
  url "https://github.com/groovybits/framealign/archive/5500db7295924969867943cf361ec06108675d61.tar.gz"
  version "0.4.0"
  sha256 "98d8670072956b795abf39551e7d76edea3b09f85fb9bdeaeb326d6627a90993"
  license "LGPL-2.1-or-later"

  option "with-existing-rust", "Use the Rust toolchain already on PATH"
  if build.with? "existing-rust"
    env :std
  else
    depends_on "rust" => :build
  end
  depends_on "ffmpeg"
  depends_on :macos

  def install
    system "cargo", "build", "--release", "--locked", "--offline", "--lib", "--bin", "framealign"
    bin.install "target/release/framealign"
    libexec.install "target/release/libframealign.a"
    (libexec/"core-revision").write("5500db7295924969867943cf361ec06108675d61\n")
  end

  test do
    assert_equal "framealign 0.4.0", shell_output("#{bin}/framealign --version").strip
    system Formula["ffmpeg"].opt_bin/"ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
           "testsrc2=s=192x108:r=16:d=1", "-threads", "1", "-c:v", "ffv1", "sample.mkv"
    data = JSON.parse(shell_output("#{bin}/framealign sample.mkv sample.mkv"))
    assert_equal "complete", data.fetch("status")
    assert_equal 16, data.fetch("matched_count")
  end
end
