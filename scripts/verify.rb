# Load the actual formula DSL with brew ruby. No keg, install, tap or network required.
require "json"
root = Pathname.new(ARGV.fetch(0)).expand_path
suite = JSON.parse((root/"suite.json").read)
%w[framealign ffmpeg-phalign].each do |name|
  path = root/"Formula"/"#{name}.rb"
  f = Formulary.from_contents(name, path, path.read)
  raise "Unexpected suite" unless f.version.to_s == suite.fetch("version")
  raise "Missing checksum" unless f.stable.checksum.to_s.match?(/\A[0-9a-f]{64}\z/)
  raise "No formula test" unless f.test_defined?
  if name == "ffmpeg-phalign"
    raise "Wrong Rust dependency" unless f.deps.any? { |d| d.name == "groovybits/ensomnia/framealign" }
    pins = suite.fetch("components")
    raise "Wrong adapter" unless f.resource("bridge").url.include?(pins.fetch("filter").fetch("revision"))
    raise "Wrong Rust version" unless path.read.include?("framealign-" + pins.fetch("core").fetch("version"))
  else
    raise "Wrong CLI" unless f.stable.url.include?(suite.fetch("components").fetch("core").fetch("revision"))
  end
  puts "#{name} #{f.version} #{f.stable.checksum}"
end
