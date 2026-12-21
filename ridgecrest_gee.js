// 2019 Ridgecrest earthquake sequence. Run in https://code.earthengine.google.com/
// Set insarAsset to the uploaded three-band TIFF asset. GRD runs with it blank.
var insarAsset = 'projects/ridgecrest-earthquake-homework/assets/ridgecrest_insar_upload';
var makeExports = true;
var roi = ee.Geometry.Rectangle([-117.84, 35.46, -117.32, 35.96], null, false);
var stable = ee.Geometry.Rectangle([-117.815, 35.47, -117.785, 35.495], null, false);
var profileStart = ee.Geometry.Point([-117.79, 35.62]);
var profileEnd = ee.Geometry.Point([-117.40, 35.81]);
var crs = 'EPSG:32611';
var profileProjection = ee.Projection(crs);
var origin = profileStart.transform(profileProjection, 1).coordinates();
var destination = profileEnd.transform(profileProjection, 1).coordinates();
var transect = ee.Geometry.LineString([origin, destination], profileProjection, false);
var grid = [30, 0, 0, 0, -30, 0];
var bands = ['VV', 'VH'];
var minCoherence = 0.35;
var minShiftCm = 15;
var minChangeDb = 2;
var phaseToCm = -100 * 0.055465763 / (4 * Math.PI);
var field = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Point([-117.5367056, 35.64403889]), {site: 'P1', usgs_id: 19, mw: 6.4, horizontal_cm: 8}),
  ee.Feature(ee.Geometry.Point([-117.5484703, 35.69672983]), {site: 'P2', usgs_id: 11274, mw: 7.1, horizontal_cm: 119}),
  ee.Feature(ee.Geometry.Point([-117.6167752, 35.80098004]), {site: 'P3', usgs_id: 10167, mw: 7.1, horizontal_cm: 110})
]);

var grds = ee.ImageCollection('COPERNICUS/S1_GRD_FLOAT')
  .filterBounds(roi)
  .filter(ee.Filter.eq('instrumentMode', 'IW'))
  .filter(ee.Filter.eq('resolution_meters', 10))
  .filter(ee.Filter.eq('relativeOrbitNumber_start', 71))
  .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))
  .filter(ee.Filter.eq('platform_number', 'A'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'));

var beforeSet = grds.filterDate('2019-07-04T13:49', '2019-07-04T13:55');
var afterSet = grds.filterDate('2019-07-16T13:49', '2019-07-16T13:55');
print('GRD before / after product IDs', beforeSet.aggregate_array('system:index'),
  afterSet.aggregate_array('system:index'));

function powerOnGrid(collection) {
  return collection.sort('system:time_start').select(bands).mosaic()
    .reproject({crs: crs, crsTransform: grid});
}

function sigmaDb(collection) {
  var source = powerOnGrid(collection);
  source = source.updateMask(source.gt(0));
  var power = source.focalMedian({radius: 1, kernelType: 'square', units: 'pixels'});
  power = power.updateMask(source.mask());
  return power.log10().multiply(10).clip(roi);
}

var before = sigmaDb(beforeSet);
var after = sigmaDb(afterSet);
var delta = after.subtract(before).rename(['dVV', 'dVH']);
var vvVis = {min: -24, max: 0};
var vhVis = {min: -32, max: -7};
var deltaVis = {min: -5, max: 5, palette: ['244c9b', 'f7f7f5', 'a92739']};
var phaseVis = {min: -Math.PI, max: Math.PI,
  palette: ['782da1', '2954d3', '1bc8d8', '2db76a', 'fbe342', 'e7493f', '782da1']};
var coherenceVis = {min: 0, max: 1, palette: ['161128', '58307e', 'a76ca9', 'f9e9b2']};
var losVis = {min: -70, max: 70, palette: ['193e82', 'f5f5f5', 'a01c32']};
var classVis = {min: 1, max: 3, palette: ['ed9932', '596ac2', 'd53555']};

function composite(img) {
  // VV_dB minus VH_dB represents 10 log10(VV/VH) from linear power.
  return img.addBands(img.select('VV').subtract(img.select('VH')).rename('ratio'))
    .visualize({bands: ['VV', 'VH', 'ratio'], min: [-24, -32, 0], max: [0, -7, 18]});
}

function regionStats(img, reducer, geometry) {
  return img.reduceRegion({reducer: reducer, geometry: geometry,
    crs: crs, crsTransform: grid, maxPixels: 1e8, tileScale: 4});
}

function exportImage(img, name) {
  Export.image.toDrive({image: img.toFloat().unmask(-9999, false), description: name,
    folder: 'Ridgecrest_EE',
    region: roi, crs: crs, crsTransform: grid, maxPixels: 1e8,
    fileFormat: 'GeoTIFF', formatOptions: {cloudOptimized: true, noData: -9999}});
}

Map.centerObject(roi, 10);
Map.setOptions('TERRAIN');
Map.addLayer(before.select('VV'), vvVis, 'Before VV (dB)', false);
Map.addLayer(after.select('VV'), vvVis, 'After VV (dB)', false);
Map.addLayer(before.select('VH'), vhVis, 'Before VH (dB)', false);
Map.addLayer(after.select('VH'), vhVis, 'After VH (dB)', false);
Map.addLayer(composite(before), {}, 'Before RGB (VV, VH, VV/VH)', false);
Map.addLayer(composite(after), {}, 'After RGB (VV, VH, VV/VH)', false);
Map.addLayer(delta.select('dVV'), deltaVis, 'Delta VV (dB)', false);
Map.addLayer(delta.select('dVH'), deltaVis, 'Delta VH (dB)', false);
print('Delta dB quantiles in the reference area:',
  regionStats(delta.abs(), ee.Reducer.percentile([50, 90, 95, 99]), stable));
print(ui.Chart.image.histogram(delta, roi, 90, 100).setOptions({
  title: 'Backscatter change distribution', hAxis: {title: 'After minus before (dB)'}
}));
if (makeExports && !insarAsset) {
  exportImage(before.addBands(after.rename(['VV_after', 'VH_after'])).addBands(delta), 'ridgecrest_grd_db');
  exportImage(composite(before), 'ridgecrest_grd_rgb_before');
  exportImage(composite(after), 'ridgecrest_grd_rgb_after');
}

if (insarAsset) {
  var insar = ee.Image(insarAsset).select([0, 1, 2], ['phase_raw', 'coherence', 'wrapped'])
    .reproject({crs: crs, crsTransform: grid}).clip(roi);
  var phase = insar.select('phase_raw');
  var coherence = insar.select('coherence');
  var valid = coherence.gte(minCoherence).and(phase.mask());
  var unreferenced = phase.multiply(phaseToCm).rename('los').updateMask(valid);
  var ref = regionStats(unreferenced, ee.Reducer.median(), stable).get('los');
  print('LOS reference median (cm, prior to subtraction)', ref);
  var los = unreferenced.subtract(ee.Number(ref));
  var shape = los.abs().gte(minShiftCm).unmask(0);
  var amplitude = delta.abs().reduce(ee.Reducer.max()).gte(minChangeDb);
  // One common valid footprint for agreement/disagreement.
  var classes = amplitude.add(shape.multiply(2)).toInt().rename('class')
    .updateMask(delta.mask().reduce(ee.Reducer.min()).and(valid));
  var km2 = ee.Image.pixelArea().divide(1e6).rename('km2');
  print('Maximum |LOS| and reference-area quantiles (cm)',
    regionStats(los.abs(), ee.Reducer.max(), roi),
    regionStats(los.abs(), ee.Reducer.percentile([50, 90, 95, 99]), stable));
  print('Area in km² by class (0 neither, 1 GRD, 2 LOS, 3 both)',
    regionStats(km2.addBands(classes), ee.Reducer.sum().group(1, 'class'), roi));
  [0.3, 0.35, 0.45].forEach(function(gamma) {
    [10, 15, 25].forEach(function(cm) {
      print('Threshold sensitivity (gamma, cm, km²)', gamma, cm,
        regionStats(km2.updateMask(coherence.gte(gamma).and(
          phase.multiply(phaseToCm).subtract(ee.Number(ref)).abs().gte(cm))), ee.Reducer.sum(), roi));
    });
  });

  Map.addLayer(insar.select('wrapped'), phaseVis, 'Wrapped phase (rad)', false);
  Map.addLayer(coherence, coherenceVis, 'Coherence (0–1)', false);
  Map.addLayer(los, losVis, 'Relative LOS displacement (cm)', false);
  Map.addLayer(classes.selfMask(), classVis, 'Combined change', true);
  Map.addLayer(transect, {color: 'ffffff'}, 'Profile A–B', false);
  var x = ee.Number(origin.get(0));
  var y = ee.Number(origin.get(1));
  var dx = ee.Number(destination.get(0)).subtract(x);
  var dy = ee.Number(destination.get(1)).subtract(y);
  var length = dx.pow(2).add(dy.pow(2)).sqrt();
  var distances = ee.List.sequence(0, length, 30);
  var samplePoints = ee.FeatureCollection(distances.map(function(distance) {
    distance = ee.Number(distance);
    var t = distance.divide(length);
    var xy = [x.add(dx.multiply(t)), y.add(dy.multiply(t))];
    return ee.Feature(ee.Geometry.Point(xy, profileProjection), {km: distance.divide(1000)});
  }));
  var samples = los.addBands(coherence).reduceRegions({
    collection: samplePoints, reducer: ee.Reducer.first(), crs: crs, crsTransform: grid
  }).sort('km');
  print(ui.Chart.feature.byFeature(samples, 'km', ['los']).setOptions({
    title: 'A–B LOS profile', hAxis: {title: 'Distance from A (km)'},
    vAxis: {title: 'LOS displacement (cm)'}, interpolateNulls: false, pointSize: 1
  }));
  Map.addLayer(field, {color: '26ebdc'}, 'USGS field sites');
  var validation = delta.addBands(coherence).addBands(los).reduceRegions({
    collection: field.map(function(f) { return f.buffer(150); }),
    reducer: ee.Reducer.median(), crs: crs, crsTransform: grid
  });
  print('USGS field checks (150 m buffers)', validation);
  if (makeExports) {
    exportImage(before.addBands(after.rename(['VV_after', 'VH_after'])).addBands(delta)
      .addBands(insar).addBands(los).addBands(classes), 'ridgecrest_gee_results');
  }
} else {
  print('Set insarAsset to enable all phase, coherence, LOS and damage analysis.');
}

var legend = ui.Panel({style: {position: 'bottom-left', padding: '8px'}});
legend.add(ui.Label('Ridgecrest | Combined change', {fontWeight: 'bold'}));
[['ed9932', 'Backscatter only'], ['596ac2', 'LOS only'], ['d53555', 'Both']].forEach(function(row) {
  legend.add(ui.Panel([
    ui.Label('', {backgroundColor: '#' + row[0], padding: '7px', margin: '3px'}),
    ui.Label(row[1], {margin: '3px'})
  ], ui.Panel.Layout.flow('horizontal')));
});
if (insarAsset) Map.add(legend);
