# Load the actual formula DSL with brew ruby. No keg, install, tap or network required.
require "json"
root = Pathname.new(ARGV.fetch(0)).expand_path
suite = JSON.parse((root/"native.json").read)
%w[framealign ffmpeg-phalign].each do |name|
  path = root/"Formula"/"#{name}.rb"
  f = Formulary.from_contents(name, path, path.read)
  raise "Unexpected native version" unless f.version.to_s == suite.fetch("components").fetch("filter").fetch("version")
  raise "Missing checksum" unless f.stable.checksum.to_s.match?(/\A[0-9a-f]{64}\z/)
  raise "No formula test" unless f.test_defined?
  if name == "ffmpeg-phalign"
    raise "Wrong Rust dependency" unless f.deps.any? { |d| d.name == "groovybits/ensomnia/framealign" }
    pins = suite.fetch("components")
    raise "Wrong adapter checksum" unless f.resource("bridge").checksum.to_s == pins.fetch("filter").fetch("sha256")
    raise "Wrong adapter" unless f.resource("bridge").url.include?(pins.fetch("filter").fetch("revision"))
    raise "Wrong Rust version" unless path.read.include?("framealign-" + pins.fetch("core").fetch("version"))
  else
    raise "Wrong core checksum" unless f.stable.checksum.to_s == suite.fetch("components").fetch("core").fetch("sha256")
    raise "Wrong CLI" unless f.stable.url.include?(suite.fetch("components").fetch("core").fetch("revision"))
  end
  puts "#{name} #{f.version} #{f.stable.checksum}"
end
