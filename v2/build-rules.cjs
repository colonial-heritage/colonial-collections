// Colonial Collections' own rules for the build of the datahub. The datahub
// applies them and does not look at what they are.
module.exports = {
  webpack(config) {
    // The lists of videos on the home page are YAML files
    // (parts/own-files/walkthrough/). The build reads them as text.
    config.module.rules.push({
      test: /\.yaml$/,
      type: 'asset/source',
    });
    return config;
  },
};
