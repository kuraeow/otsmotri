select json_build_array(a.id,u.id,a."originalPath",a."originalFileName",e."fileSizeInByte",a.width,a.height,a."localDateTime"::date,p.path,encode(a.checksum,'hex'),a."checksumAlgorithm",a.type,t.path,a."updatedAt",a."livePhotoVideoId",a."isFavorite",a."localDateTime",e.model)
from asset a join "user" u on u.id=a."ownerId" join asset_exif e on e."assetId"=a.id left join asset_file p on a.id=p."assetId" and p.type='preview' and not p."isEdited"
left join asset_file t on a.id=t."assetId" and t.type='thumbnail' and not t."isEdited"
where a."deletedAt" is null and not a."isOffline" and a.visibility='timeline';
