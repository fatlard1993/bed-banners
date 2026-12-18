package justfatlard.bed_banners.gametest;

import justfatlard.bed_banners.BedBlanket;
import justfatlard.pandorical.api.PandoricalApi;
import justfatlard.pandorical.gametest.Pictures;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestServerConnection;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestServerContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderGetter;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BannerPattern;
import net.minecraft.world.level.block.entity.BannerPatternLayers;
import net.minecraft.world.level.block.entity.BannerPatterns;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BedPart;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.phys.Vec3;

/**
 * The picture for the readme and the mod page: four dyed beds side by side on a plank floor, each
 * wearing a different pattern from the loom on its blanket.
 */
public final class Showcase implements FabricClientGameTest {
	private static final long SEED = 20261218L;

	@Override
	public void runTest(ClientGameTestContext context) {
		// Only a picture comes of this, so without -Ppictures its world is not built at all.
		if (!Pictures.wanted()) return;
		try (TestSingleplayerContext world = Pictures.world(context, SEED)) {
			TestServerContext server = world.getServer();
			TestServerConnection connection = world.getConnection();
			connection.waitForChunksRender();
			// The blanket is drawn by Pandorical's client, so it has to have said hello first.
			server.waitFor(s -> PandoricalApi.isAvailable(connection.getServerPlayer()));
			Pictures.stage(context, server, Pictures.MORNING);

			BlockPos at = server.computeOnServer(s -> {
				BlockPos spawn = connection.getServerPlayer().blockPosition();
				return Pictures.dryGround(s.overworld(), spawn.getX(), spawn.getZ(), 24);
			});
			if (at == null) throw new AssertionError("no dry ground near spawn");
			Vec3[] camera = new Vec3[1];
			server.runOnServer(s -> {
				ServerLevel level = s.overworld();
				Pictures.clearAround(level, at, 10, 8);
				for (BlockPos pos : BlockPos.betweenClosed(at.offset(-5, -1, -4), at.offset(5, -1, 8))) {
					level.setBlock(pos, Blocks.SPRUCE_PLANKS.defaultBlockState(), 3);
					for (int up = 1; up <= 5; up++) level.setBlock(pos.above(up), Blocks.AIR.defaultBlockState(), 3);
				}
				HolderGetter<BannerPattern> patterns = level.registryAccess().lookupOrThrow(Registries.BANNER_PATTERN);
				bed(level, at.offset(-3, 0, 0), Blocks.BED.red(), Items.BED.red(), new BannerPatternLayers.Builder()
					.addIfRegistered(patterns, BannerPatterns.STRAIGHT_CROSS, DyeColor.WHITE)
					.addIfRegistered(patterns, BannerPatterns.BORDER, DyeColor.YELLOW).build());
				bed(level, at.offset(-1, 0, 0), Blocks.BED.lightBlue(), Items.BED.lightBlue(), new BannerPatternLayers.Builder()
					.addIfRegistered(patterns, BannerPatterns.RHOMBUS_MIDDLE, DyeColor.WHITE)
					.addIfRegistered(patterns, BannerPatterns.CIRCLE_MIDDLE, DyeColor.BLUE).build());
				bed(level, at.offset(1, 0, 0), Blocks.BED.lime(), Items.BED.lime(), new BannerPatternLayers.Builder()
					.addIfRegistered(patterns, BannerPatterns.CREEPER, DyeColor.BLACK).build());
				bed(level, at.offset(3, 0, 0), Blocks.BED.purple(), Items.BED.purple(), new BannerPatternLayers.Builder()
					.addIfRegistered(patterns, BannerPatterns.STRIPE_DOWNRIGHT, DyeColor.YELLOW)
					.addIfRegistered(patterns, BannerPatterns.STRIPE_DOWNLEFT, DyeColor.YELLOW)
					.addIfRegistered(patterns, BannerPatterns.FLOWER, DyeColor.MAGENTA).build());
				camera[0] = Vec3.atBottomCenterOf(at).add(0, 2.2, 5.2);
			});
			Pictures.look(server, camera[0], Vec3.atCenterOf(at).add(0, -0.3, -0.4));
			Pictures.shoot(context, connection, "beds");
		}
	}

	/** A bed with its head to the north and its foot here, laid with this pattern as if just placed. */
	private static void bed(ServerLevel level, BlockPos foot, net.minecraft.world.level.block.Block block,
			net.minecraft.world.item.Item item, BannerPatternLayers layers) {
		BlockState footState = block.defaultBlockState()
			.setValue(BlockStateProperties.HORIZONTAL_FACING, Direction.NORTH)
			.setValue(BlockStateProperties.BED_PART, BedPart.FOOT);
		level.setBlock(foot, footState, 3);
		level.setBlock(foot.north(), footState.setValue(BlockStateProperties.BED_PART, BedPart.HEAD), 3);
		ItemStack stack = new ItemStack(item);
		stack.set(DataComponents.BANNER_PATTERNS, layers);
		BedBlanket.lay(level, foot, footState, stack);
	}
}
