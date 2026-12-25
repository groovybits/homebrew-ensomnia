class Framealign < Formula
  desc "Match corresponding frames and measure relative audio and video timing"
  homepage "https://github.com/groovybits/framealign"
  url "https://github.com/groovybits/framealign/archive/566e44d100234d83c8f92e0e260b0ebed056cc4a.tar.gz"
  version "0.7.0"
  sha256 "278316347cd636c83c949c63d523602230c75066f5217c2bbaf9eb426b20a5bd"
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
    (libexec/"core-revision").write("566e44d100234d83c8f92e0e260b0ebed056cc4a\n")
  end

  test do
    assert_equal "framealign 0.7.0", shell_output("#{bin}/framealign --version").strip
    system Formula["ffmpeg"].opt_bin/"ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
           "testsrc2=s=192x108:r=16:d=1", "-threads", "1", "-c:v", "ffv1", "sample.mkv"
    data = JSON.parse(shell_output("#{bin}/framealign sample.mkv sample.mkv"))
    assert_equal "complete", data.fetch("status")
    assert_equal 16, data.fetch("matched_count")
  end
end
